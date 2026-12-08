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

- [ ] Security gates before deploy: Gitleaks (secrets), Bandit (Python SAST), Trivy (image CVEs)
- [ ] Post-deploy health check that fails the job on a non-200 response
- [ ] Push images to GitHub Container Registry and pull them on the server
- [ ] Branch protection requiring PRs and a passing build

## Demo

Live demo available on request.

## Screenshots

**Pipeline run (build and deploy)**

![GitHub Actions run](docs/screenshots/actions-green.png)

**Application served through Nginx**

![App response](docs/screenshots/app-browser.png)

**Containers on the EC2 server**

![docker compose ps](docs/screenshots/compose-ps.png)
