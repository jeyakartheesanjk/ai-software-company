use anyhow::{bail, Context, Result};
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::env;
use std::fs;
use std::path::{Component, Path, PathBuf};
use std::process::Command;

#[derive(Serialize)]
struct PlanRequest { project_brief: String }
#[derive(Serialize)]
struct DevelopRequest { project_brief: String, plan: Value }
#[derive(Serialize)]
struct ReviewRequest {
    project_brief: String,
    file_names: Vec<String>,
    test_output: String,
}
#[derive(Deserialize)]
struct FileBundle {
    files: std::collections::HashMap<String, String>,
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

fn write_project_files(
    workspace: &Path,
    files: &std::collections::HashMap<String, String>,
) -> Result<Vec<String>> {
    let mut names = Vec::new();
    for (name, body) in files {
        let relative = safe_relative_path(name)?;
        let destination = workspace.join(&relative);
        if !destination.starts_with(workspace) { bail!("Path escaped workspace"); }
        if let Some(parent) = destination.parent() { fs::create_dir_all(parent)?; }
        fs::write(&destination, body)
            .with_context(|| format!("Could not write {name}"))?;
        names.push(name.clone());
    }
    Ok(names)
}

fn docker_test(workspace: &Path) -> Result<String> {
    let mount = format!("{}:/workspace:ro", workspace.display());
    let output = Command::new("docker")
        .args([
            "run", "--rm", "--network", "none", "--read-only",
            "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
            "--memory", "512m", "--cpus", "1", "--pids-limit", "64",
            "--user", "10001:10001",
            "--tmpfs", "/tmp:rw,noexec,nosuid,size=64m",
            // FIX 1 (mine): the project is mounted read-only, so compileall cannot write __pycache__ next to the
            // sources and always exits 1. Send the bytecode cache to the container's /tmp instead.
            "-e", "PYTHONPYCACHEPREFIX=/tmp/pycache",
            "-v", &mount, "-w", "/workspace", "python:3.12-slim",
            "sh", "-lc",
            "python -m compileall -q . && python -m unittest discover -s tests -v",
        ])
        .output().context("Could not start Docker. Is Docker running?")?;
    let stdout = String::from_utf8_lossy(&output.stdout);
    let stderr = String::from_utf8_lossy(&output.stderr);
    let combined = format!("{stdout}\n{stderr}");
    if !output.status.success() { bail!("Docker tests failed:\n{combined}"); }
    Ok(combined)
}

fn deterministic_checks(workspace: &Path, names: &[String]) -> Result<()> {
    let banned = ["eval(", "exec(", "os.system(", "subprocess."];
    for name in names {
        if !name.ends_with(".py") { continue; }
        let path = workspace.join(safe_relative_path(name)?);
        let content = fs::read_to_string(&path)?;
        for pattern in banned {
            if content.contains(pattern) {
                bail!("Security gate: found {pattern} in {name}");
            }
        }
    }
    Ok(())
}

#[tokio::main]
async fn main() -> Result<()> {
    let agent_url = env::var("AGENT_URL")
        .unwrap_or_else(|_| "http://127.0.0.1:8000".to_string());
    let project_brief = env::args().skip(1).collect::<Vec<_>>().join(" ");
    if project_brief.len() < 10 {
        bail!("Pass a project brief as a command-line argument");
    }

    let workspace = PathBuf::from("../workspace/current");
    if workspace.exists() { fs::remove_dir_all(&workspace)?; }
    fs::create_dir_all(&workspace)?;
    let client = reqwest::Client::new();

    println!("\n[CEO] Creating project plan...");
    let plan: Value = client.post(format!("{agent_url}/plan"))
        .json(&PlanRequest { project_brief: project_brief.clone() })
        .send().await?.error_for_status()?.json().await?;
    println!("{}", serde_json::to_string_pretty(&plan)?);

    println!("\n[DEVELOPER] Generating project files...");
    let bundle: FileBundle = client.post(format!("{agent_url}/develop"))
        .json(&DevelopRequest { project_brief: project_brief.clone(), plan: plan.clone() })
        .send().await?.error_for_status()?.json().await?;
    let names = write_project_files(&workspace, &bundle.files)?;
    println!("Generated {} files:", names.len());
    for name in &names { println!(" - {name}"); }

    println!("\n[TESTER] Running restricted Docker test container...");
    let test_output = docker_test(&workspace)?;
    println!("{test_output}");

    println!("\n[SECURITY] Running deterministic checks...");
    deterministic_checks(&workspace, &names)?;

    println!("\n[SECURITY] Asking the security review agent...");
    let review: Value = client.post(format!("{agent_url}/review"))
        .json(&ReviewRequest {
            project_brief: project_brief.clone(),
            file_names: names.clone(),
            test_output: test_output.clone(),
        })
        .send().await?.error_for_status()?.json().await?;
    println!("{}", serde_json::to_string_pretty(&review)?);

    let overall = review["overall"].as_str().unwrap_or("REVIEW_REQUIRED");
    if overall != "PASS" {
        bail!("Security review did not return PASS. Deployment blocked.");
    }

    println!("\n[DEPLOYMENT] Building local Docker image...");
    let build = Command::new("docker")
        .args(["build", "-t", "jk-agentworks-demo:latest", "."])
        .current_dir(&workspace).output()
        .context("Could not execute docker build")?;
    if !build.status.success() {
        bail!("Docker build failed:\n{}", String::from_utf8_lossy(&build.stderr));
    }

    let report = json!({
        "project_brief": project_brief,
        "plan": plan,
        "files": names,
        "test_output": test_output,
        "security_review": review,
        "image": "jk-agentworks-demo:latest",
        "release_status": "BUILT_NOT_DEPLOYED",
        "human_approval_required": true
    });
    fs::create_dir_all("../reports")?;
    fs::write("../reports/latest-run.json", serde_json::to_vec_pretty(&report)?)?;
    println!("\n[COMPANY REPORT]");
    println!("Docker image built: jk-agentworks-demo:latest");
    println!("Status: BUILT_NOT_DEPLOYED");
    println!("Human approval is required before release.");
    println!("Report: ../reports/latest-run.json");
    Ok(())
}
