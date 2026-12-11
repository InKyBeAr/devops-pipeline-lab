# devops-pipeline-lab

![CI/CD](https://github.com/InKyBeAr/devops-pipeline-lab/actions/workflows/ci-cd.yml/badge.svg)

A containerized Python (Flask) service served through an Nginx reverse proxy, deployed to AWS EC2 automatically with GitHub Actions on every merge to `main`.

Built to practice real DevOps workflows end to end: Git branching and pull requests, Docker and Compose, CI/CD, and Linux server administration.

## Architecture

```
developer --git push--> GitHub --> GitHub Actions
                                     |  build image (on PRs and pushes)
                                     |  deploy (pushes to main only)
                                     v
                          SSH --> AWS EC2 (Ubuntu 24.04)
                                     |  git pull + docker compose up -d --build
                                     v
   internet --:80--> [ Nginx container ] --:8000--> [ Flask + Gunicorn container ]
```

Only Nginx is published to the host. The app container is reachable only inside the Compose network.

## Tech stack

| Area | Tools |
|---|---|
| App | Python 3.12, Flask, Gunicorn |
| Containers | Docker, Docker Compose |
| Reverse proxy | Nginx (alpine) |
| CI/CD | GitHub Actions |
| Cloud | AWS EC2, security groups, SSH key pairs |
| OS and tooling | Ubuntu 24.04 (WSL2 and EC2), Bash, Git |

## Run locally

Requires Docker with the Compose plugin.

```bash
git clone https://github.com/InKyBeAr/devops-pipeline-lab.git
cd devops-pipeline-lab
docker compose up -d --build
curl localhost/          # JSON greeting through Nginx
curl localhost/health    # {"status": "ok"}
docker compose down
```

## CI/CD pipeline

Defined in `.github/workflows/ci-cd.yml`.

| Event | `build` job | `deploy` job |
|---|---|---|
| Pull request to `main` | runs | skipped |
| Push or merge to `main` | runs | runs (only if `build` passes) |

- **build:** builds the Docker image, so a broken Dockerfile is caught before merge.
- **deploy:** connects to the EC2 server over SSH, pulls the latest code and runs `docker compose up -d --build`.
- Credentials (`EC2_SSH_KEY`, `EC2_HOST`, `EC2_USER`) live in GitHub Actions Secrets. The deploy uses a dedicated SSH key that is used for nothing else.

## Project structure

```
.
├── app/
│   ├── main.py            # Flask app (/ and /health)
│   ├── requirements.txt   # pinned dependencies
│   ├── Dockerfile
│   └── .dockerignore
├── nginx/
│   └── default.conf       # reverse proxy to app:8000
├── .github/workflows/
│   └── ci-cd.yml          # build and deploy pipeline
└── docker-compose.yml
```

## Design decisions

- **Non-root container user:** limits the damage if the app is compromised.
- **Layer ordering in the Dockerfile:** dependencies are installed before the code is copied, so code changes reuse the cached dependency layer.
- **`expose` for the app, `ports` for Nginx:** one public entry point; internal services stay off the host network.
- **Pinned versions** for Python packages and the Nginx image, for reproducible builds.
- **Pull request workflow:** changes reach `main` through reviewed PRs with a passing build.

## Troubleshooting log

Real problems hit while building the pipeline:

1. **`ssh-keyscan` failed in the deploy job.** The security group allowed SSH only from my own IP, so GitHub's runner could not connect. Fixed by opening port 22 to the internet for this lab (key-only authentication). For production, I would use a self-hosted runner, AWS SSM or a VPN instead.
2. **`Could not resolve hostname`.** The `EC2_USER` secret contained a trailing newline, which split the SSH command across two lines. The masked log showed `@` on its own line, which gave it away. Fixed by re-entering the secret without the newline.

## Roadmap

- [x] Security gates before deploy: Gitleaks (secrets), Bandit (Python SAST), Trivy (image CVEs)
- [ ] Post-deploy health check that fails the job on a non-200 response
- [ ] Push images to GitHub Container Registry and pull them on the server
- [x] Branch protection requiring PRs and a passing build

## Demo

Live demo available on request.

## Screenshots

**Pipeline run (build and deploy)**

![GitHub Actions run](docs/screenshots/actions-green.png)

**Application served through Nginx**

![App response](docs/screenshots/app-browser.png)

**Containers on the EC2 server**

![docker compose ps](docs/screenshots/compose-ps.png)

## Security gates (DevSecOps)

Every pull request runs three automated checks before anything can be merged or deployed. `deploy` only runs if all of them pass.

| Gate | Tool | What it catches | Fails the check when |
|---|---|---|---|
| Secrets scan | Gitleaks | Hardcoded keys, tokens and passwords in code and Git history | any secret is found |
| SAST | Bandit | Insecure Python patterns (shell injection, hardcoded credentials, unsafe functions) | a medium or high severity issue is found |
| Image scan | Trivy | Known CVEs in OS packages and Python libraries in the built image | a fixable HIGH or CRITICAL vulnerability is found |

`main` is protected by a branch ruleset: changes need a pull request, and the `build`, `secrets-scan` and `sast` checks must pass.

### Verified by breaking it on purpose
A test branch with a fake AWS key and a `subprocess` call using `shell=True` on a function argument turned the Gitleaks and Bandit checks red and blocked the merge. The branch was deleted without merging.

### Real finding fixed
The first Trivy scan reported 54 HIGH and CRITICAL findings in the base image. Filtering to fixable ones left 7 (OpenSSL and zstd packages). Adding an OS package upgrade step to the Dockerfile cleared them, and the pipeline now fails if fixable ones come back.

## Infrastructure as Code (Terraform)

The `infra/` folder provisions an AWS EC2 instance, security group and key pair with Terraform, as a repeatable alternative to console clicks.

```bash
cd infra
terraform init
terraform plan      # preview, creates nothing
terraform apply     # create
terraform destroy   # remove everything it created
```

- Variables for region, instance type, allowed SSH range and key path
- A data source looks up the latest Ubuntu 24.04 image
- Outputs print the public IP and SSH command
- State files are excluded from Git; the provider version is pinned by the committed lock file

![Grafana dashboard](docs/screenshots/grafana-dashboard.png)

## Monitoring (Prometheus and Grafana)

The Flask app exposes request metrics through `prometheus-flask-exporter`. Prometheus scrapes them and Grafana charts them.

```bash
docker compose --profile monitoring up -d --build
# Prometheus: http://localhost:9090   Grafana: http://localhost:3000
```

- Both services bind to `127.0.0.1` only and sit behind a Compose profile, so the normal deploy on the small EC2 instance does not start them
- Nginx returns 404 for `/metrics`, so metrics are never public; Prometheus scrapes the app directly over the internal Docker network
- Named volumes keep Prometheus data and Grafana dashboards across restarts
- Example queries: `sum(rate(flask_http_request_total[1m]))` for requests per second, and a `histogram_quantile` over the duration histogram for p95 latency

## Kubernetes (local kind cluster)

The `k8s/` folder runs the app on a local Kubernetes cluster created with kind.

```bash
kind create cluster --name lab
docker build -t lab-app:k8s ./app
kind load docker-image lab-app:k8s --name lab
kubectl apply -f k8s/
kubectl get deploy,pods,svc
```

- Deployment with 2 replicas, readiness and liveness probes on `/health`, and CPU and memory requests and limits
- Service load-balances traffic across the pods
- Verified self-healing (deleted pod replaced automatically), scaling with `kubectl scale`, and a zero-downtime rolling update with `kubectl rollout undo` for rollback
- Not part of the CI/CD deploy; the EC2 server still runs Docker Compose
