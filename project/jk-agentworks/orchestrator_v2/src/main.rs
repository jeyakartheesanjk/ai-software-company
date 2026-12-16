// V2 (mine): the script's orchestrator plus the script's own "next steps" and creator notes. Changes are marked "V2:".
//  - ONE bounded repair attempt: the failure log goes back to the developer (the script: "one bounded repair attempt")
//  - deterministic gates run BEFORE any generated code executes (V1 ran the tests first, then scanned)
//  - required-files gate (app, tests, Dockerfile) and a stdlib-only import gate (AST, inside the sandbox)
//  - process timeouts and bounded output capture (the creator note: "robust process timeouts, bounded output")
//  - the security reviewer receives file contents + a Bandit report (V1's reviewer saw only file names)
//  - --memory-swap equal to --memory, so swap can't stretch the limit (my probe held 768 MiB in a 512 MB box)
//  - docker build runs with --network none; per-stage timings and attempts go into the report
use anyhow::{bail, Context, Result};
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::collections::HashMap;
use std::env;
use std::fs;
use std::io::Read;
use std::path::{Component, Path, PathBuf};
use std::process::{Command, Stdio};
use std::time::{Duration, Instant};

const MAX_REPAIRS: usize = 1; // V2: the script's "one bounded repair attempt"
const TEST_TIMEOUT: Duration = Duration::from_secs(120); // V2
const BUILD_TIMEOUT: Duration = Duration::from_secs(300); // V2
const MAX_OUTPUT: usize = 20_000; // V2: bounded output capture (characters)

#[derive(Serialize)]
struct PlanRequest { project_brief: String }
#[derive(Serialize)]
struct DevelopRequest { project_brief: String, plan: Value, feedback: String, previous_files: HashMap<String, String> }
#[derive(Serialize)]
struct ReviewRequest {
    project_brief: String,
    file_names: Vec<String>,
    test_output: String,
    files: HashMap<String, String>,
    scanner_report: String,
}
#[derive(Deserialize)]
struct FileBundle {
    files: HashMap<String, String>,
}

fn safe_relative_path(name: &str) -> Result<PathBuf> {
    let path = Path::new(name);
    if path.as_os_str().is_empty() || path.is_absolute() {
        bail!("Absolute or empty path rejected: {name}");
    }
    for component in path.components() {
        match component {
            Component::Normal(_) => {},
            _ => bail!("Unsafe path rejected: {name}"),
        }
    }
    Ok(path.to_path_buf())
}

fn write_project_files(workspace: &Path, files: &HashMap<String, String>) -> Result<Vec<String>> {
    // V2: validate EVERY path before writing ANY file (V1 could write some files, then bail on a bad one)
    for name in files.keys() { safe_relative_path(name)?; }
    let mut names = Vec::new();
    for (name, body) in files {
        let relative = safe_relative_path(name)?;
        let destination = workspace.join(&relative);
        if !destination.starts_with(workspace) { bail!("Path escaped workspace"); }
        if let Some(parent) = destination.parent() { fs::create_dir_all(parent)?; }
        fs::write(&destination, body).with_context(|| format!("Could not write {name}"))?;
        names.push(name.clone());
    }
    names.sort();
    Ok(names)
}

fn clip(s: &str) -> String {
    if s.chars().count() <= MAX_OUTPUT { return s.to_string(); }
    let head: String = s.chars().take(MAX_OUTPUT).collect();
    format!("{head}\n...[output truncated at {MAX_OUTPUT} characters]")
}

/// V2: run a fixed command with a hard timeout and bounded output. Returns (success, combined output).
fn run_bounded(mut cmd: Command, timeout: Duration) -> Result<(bool, String)> {
    let mut child = cmd.stdout(Stdio::piped()).stderr(Stdio::piped()).spawn().context("Could not start command")?;
    let mut out = child.stdout.take().unwrap();
    let mut err = child.stderr.take().unwrap();
    let t_out = std::thread::spawn(move || { let mut b = Vec::new(); let _ = out.read_to_end(&mut b); b });
    let t_err = std::thread::spawn(move || { let mut b = Vec::new(); let _ = err.read_to_end(&mut b); b });
    let start = Instant::now();
    let status = loop {
        if let Some(s) = child.try_wait()? { break Some(s); }
        if start.elapsed() > timeout { let _ = child.kill(); let _ = child.wait(); break None; }
        std::thread::sleep(Duration::from_millis(100));
    };
    let combined = format!("{}\n{}", String::from_utf8_lossy(&t_out.join().unwrap()),
                           String::from_utf8_lossy(&t_err.join().unwrap()));
    match status {
        Some(s) => Ok((s.success(), clip(&combined))),
        None => Ok((false, clip(&format!("{combined}\nKILLED: timeout after {}s", timeout.as_secs())))),
    }
}

fn sandbox(workspace: &Path, name: &str, script: &str) -> Command {
    let mount = format!("{}:/workspace:ro", workspace.display());
    let mut c = Command::new("docker");
    c.args([
        "run", "--rm", "--name", name, "--network", "none", "--read-only",
        "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
        "--memory", "512m",
        "--memory-swap", "512m", // V2: without this, Docker allows 512 MB of swap on top (my probe held 768 MiB)
        "--cpus", "1", "--pids-limit", "64",
        "--user", "10001:10001",
        "--tmpfs", "/tmp:rw,noexec,nosuid,size=64m",
        "-e", "PYTHONPYCACHEPREFIX=/tmp/pycache", // FIX 1 (same as V1+FIX)
        "-v", &mount, "-w", "/workspace", "python:3.12-slim",
        "sh", "-lc", script,
    ]);
    c
}

fn docker_test(workspace: &Path) -> Result<(bool, String)> {
    let name = format!("jk-tester-{}", std::process::id());
    let r = run_bounded(sandbox(workspace, &name,
        "python -m compileall -q . && python -m unittest discover -s tests -v"), TEST_TIMEOUT)?;
    let _ = Command::new("docker").args(["rm", "-f", &name]).output(); // V2: no orphan container after a timeout
    Ok(r)
}

/// V2: required files: an app module, at least one test under tests/, a Dockerfile.
fn required_files_gate(names: &[String]) -> Result<(), String> {
    let mut missing = Vec::new();
    if !names.iter().any(|n| n.ends_with(".py") && !n.starts_with("tests/")) { missing.push("an application .py file"); }
    if !names.iter().any(|n| n.starts_with("tests/") && n.ends_with(".py")) { missing.push("tests/test_*.py"); }
    if !names.iter().any(|n| n == "Dockerfile") { missing.push("Dockerfile"); }
    if missing.is_empty() { Ok(()) } else { Err(format!("Required files missing: {}", missing.join(", "))) }
}

fn deterministic_checks(workspace: &Path, names: &[String]) -> Result<(), String> {
    let banned = ["eval(", "exec(", "os.system(", "subprocess."];
    for name in names {
        if !name.ends_with(".py") { continue; }
        let path = workspace.join(safe_relative_path(name).map_err(|e| e.to_string())?);
        let content = fs::read_to_string(&path).map_err(|e| e.to_string())?;
        for pattern in banned {
            if content.contains(pattern) { return Err(format!("Security gate: found {pattern} in {name}")); }
        }
    }
    Ok(())
}

/// V2: stdlib-only gate. Parses (never runs) every .py file with Python's ast module inside the sandbox and lists
/// imports that are neither standard library nor a module of the project itself.
fn import_gate(workspace: &Path) -> Result<(), String> {
    let script = r#"python - <<'PY'
import ast, pathlib, sys
local = {p.stem for p in pathlib.Path('.').rglob('*.py')} | {p.name for p in pathlib.Path('.').iterdir() if p.is_dir()}
bad = set()
for p in pathlib.Path('.').rglob('*.py'):
    for node in ast.walk(ast.parse(p.read_text(), str(p))):
        mods = [a.name for a in node.names] if isinstance(node, ast.Import) else \
               [node.module] if isinstance(node, ast.ImportFrom) and node.module and node.level == 0 else []
        for m in mods:
            top = m.split('.')[0]
            if top not in sys.stdlib_module_names and top not in local:
                bad.add(f"{p}: {top}")
print("\n".join(sorted(bad)))
sys.exit(1 if bad else 0)
PY"#;
    let name = format!("jk-importgate-{}", std::process::id());
    let (ok, out) = run_bounded(sandbox(workspace, &name, script), TEST_TIMEOUT).map_err(|e| e.to_string())?;
    let _ = Command::new("docker").args(["rm", "-f", &name]).output();
    if ok { Ok(()) } else { Err(format!("Import gate: not in the Python standard library:\n{}", out.trim())) }
}

fn push_stage(stages: &mut Vec<Value>, name: &str, t: Instant, outcome: &str) {
    stages.push(json!({"stage": name, "seconds": (t.elapsed().as_secs_f64() * 10.0).round() / 10.0,
                       "outcome": outcome}));
}

fn read_files(workspace: &Path, names: &[String]) -> HashMap<String, String> {
    names.iter().filter_map(|n| fs::read_to_string(workspace.join(n)).ok().map(|b| (n.clone(), b))).collect()
}

#[tokio::main]
async fn main() -> Result<()> {
    let agent_url = env::var("AGENT_URL").unwrap_or_else(|_| "http://127.0.0.1:8000".to_string());
    let project_brief = env::args().skip(1).collect::<Vec<_>>().join(" ");
    if project_brief.len() < 10 {
        bail!("Pass a project brief as a command-line argument");
    }
    let root = fs::canonicalize("..")?; // V2: absolute paths, so the Bandit scan and Docker see the same folder
    let workspace = root.join("workspace").join("current");
    if workspace.exists() { fs::remove_dir_all(&workspace)?; }
    fs::create_dir_all(&workspace)?;
    let client = reqwest::Client::builder().timeout(Duration::from_secs(300)).build()?; // V2: request timeout
    let t0 = Instant::now();
    let mut stages: Vec<Value> = Vec::new();

    println!("\n[CEO] Creating project plan...");
    let t = Instant::now();
    let plan: Value = client.post(format!("{agent_url}/plan"))
        .json(&PlanRequest { project_brief: project_brief.clone() })
        .send().await?.error_for_status()?.json().await?;
    println!("{}", serde_json::to_string_pretty(&plan)?);
    push_stage(&mut stages, "plan", t, "ok");

    // V2: develop -> gates -> test, with at most MAX_REPAIRS repair attempts
    let mut feedback = String::new();
    let mut previous: HashMap<String, String> = HashMap::new();
    let mut names = Vec::new();
    let mut test_output = String::new();
    let mut passed = false;
    let mut attempts = 0;
    for attempt in 0..=MAX_REPAIRS {
        attempts = attempt + 1;
        let label = if attempt == 0 { "Generating project files".to_string() }
                    else { format!("REPAIR attempt {attempt}/{MAX_REPAIRS}: sending the failure log back") };
        println!("\n[DEVELOPER] {label}...");
        let t = Instant::now();
        let bundle: FileBundle = client.post(format!("{agent_url}/develop"))
            .json(&DevelopRequest { project_brief: project_brief.clone(), plan: plan.clone(),
                                    feedback: feedback.clone(), previous_files: previous.clone() })
            .send().await?.error_for_status()?.json().await?;
        if workspace.exists() { fs::remove_dir_all(&workspace)?; }
        fs::create_dir_all(&workspace)?;
        names = write_project_files(&workspace, &bundle.files)?;
        println!("Generated {} files:", names.len());
        for name in &names { println!(" - {name}"); }
        push_stage(&mut stages, &format!("develop#{attempts}"), t, "ok");
        previous = read_files(&workspace, &names);

        println!("\n[GATES] Required files, banned patterns, stdlib-only imports (before running anything)...");
        let t = Instant::now();
        let gate = required_files_gate(&names)
            .and_then(|_| deterministic_checks(&workspace, &names))
            .and_then(|_| import_gate(&workspace));
        if let Err(reason) = gate {
            println!("GATE FAILED: {reason}");
            push_stage(&mut stages, &format!("gates#{attempts}"), t, "fail");
            feedback = reason;
            continue;
        }
        println!("Gates passed.");
        push_stage(&mut stages, &format!("gates#{attempts}"), t, "ok");

        println!("\n[TESTER] Running restricted Docker test container (timeout {}s)...", TEST_TIMEOUT.as_secs());
        let t = Instant::now();
        let (ok, out) = docker_test(&workspace)?;
        println!("{out}");
        push_stage(&mut stages, &format!("test#{attempts}"), t, if ok { "pass" } else { "fail" });
        test_output = out;
        if ok { passed = true; break; }
        feedback = format!("The tests failed in the sandbox:\n{test_output}");
    }

    let finish = |status: &str, review: &Value, stages: &Vec<Value>, image: Value| -> Result<()> {
        let report = json!({
            "version": "v2", "project_brief": project_brief, "plan": plan, "files": names,
            "attempts": attempts, "test_output": test_output, "security_review": review,
            "stages": stages, "total_seconds": (t0.elapsed().as_secs_f64() * 10.0).round() / 10.0,
            "image": image, "release_status": status, "human_approval_required": true
        });
        fs::create_dir_all("../reports")?;
        fs::write("../reports/latest-run.json", serde_json::to_vec_pretty(&report)?)?;
        println!("\n[COMPANY REPORT]\nStatus: {status}\nAttempts: {attempts}\nReport: ../reports/latest-run.json");
        Ok(())
    };
    if !passed {
        finish("BLOCKED_TESTS", &Value::Null, &stages, Value::Null)?;
        bail!("Tests did not pass after {attempts} attempt(s). Deployment blocked.");
    }

    println!("\n[SECURITY] Bandit static scan (parses the code, never runs it)...");
    let t = Instant::now();
    let scan: Value = client.post(format!("{agent_url}/scan"))
        .json(&json!({"workspace": workspace.display().to_string()}))
        .send().await?.error_for_status()?.json().await?;
    println!("{}", serde_json::to_string_pretty(&scan)?);
    push_stage(&mut stages, "bandit", t, "ok");

    println!("\n[SECURITY] Asking the security review agent (with file contents)...");
    let t = Instant::now();
    let review: Value = client.post(format!("{agent_url}/review"))
        .json(&ReviewRequest {
            project_brief: project_brief.clone(), file_names: names.clone(), test_output: test_output.clone(),
            files: read_files(&workspace, &names), scanner_report: scan.to_string(),
        })
        .send().await?.error_for_status()?.json().await?;
    println!("{}", serde_json::to_string_pretty(&review)?);
    let overall = review["overall"].as_str().unwrap_or("REVIEW_REQUIRED").to_string();
    push_stage(&mut stages, "review", t, &overall);
    if overall != "PASS" {
        finish("BLOCKED_SECURITY_REVIEW", &review, &stages, Value::Null)?;
        bail!("Security review did not return PASS. Deployment blocked.");
    }

    println!("\n[DEPLOYMENT] Building local Docker image (no network during the build)...");
    let t = Instant::now();
    let mut build = Command::new("docker");
    build.args(["build", "--network", "none", "-t", "jk-agentworks-demo:latest", "."]).current_dir(&workspace);
    let (ok, out) = run_bounded(build, BUILD_TIMEOUT)?;
    push_stage(&mut stages, "build", t, if ok { "ok" } else { "fail" });
    if !ok {
        println!("{out}");
        finish("BLOCKED_BUILD", &review, &stages, Value::Null)?;
        bail!("Docker build failed.");
    }
    println!("Docker image built: jk-agentworks-demo:latest");
    println!("Status: BUILT_NOT_DEPLOYED");
    println!("Human approval is required before release.");
    finish("BUILT_NOT_DEPLOYED", &review, &stages, json!("jk-agentworks-demo:latest"))?;
    Ok(())
}
