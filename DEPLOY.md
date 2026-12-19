# LaunchDesk deployment

The hosted portfolio preview uses a static build of LaunchDesk_Demo.html and has no backend. It simulates administrator and agent views and saves fictional records in browser storage. Do not put real data in either edition.

## Windows local server

Extract the ZIP into a new writable folder. Install Python 3.12. Double-click Start_Windows.cmd. Allow the first dependency installation to complete. Open http://127.0.0.1:8022/ and register with a unique username, a password of at least 12 characters and a workspace name. Registration is local. There is no email delivery or password recovery. Stop with Ctrl+C.

## Private pilot container recipe

Requires Docker Compose v2 and persistent disk on one trusted host. This recipe has not been run in Docker. The first command starts only the loopback app. Keep access restricted to the project team. Use SSH port forwarding for first setup on a remote machine.

~~~sh
docker compose up -d --build
~~~

Register the first administrator on localhost and verify the account. Stop the containers with `docker compose down` without deleting volumes. On a host with a dedicated DNS name pointing to it and ports 80 and 443 available, set DESK_HOSTNAME to that bare name. Configure access restrictions on the host before starting the proxy.

~~~sh
export DESK_HOSTNAME=desk.example.org
docker compose -f compose.yaml -f compose.private.yaml config
docker compose -f compose.yaml -f compose.private.yaml up -d --build
~~~

Use HTTPS after this switch. The overlay adds Caddy, enables Secure cookies and requires an invitation for new registrations. Existing accounts can create their own workspaces. The overlay does not forward hosted provider secrets. Keep those features disabled until reviewed. The backend sees a shared proxy IP for sign-in throttling. Test sign-in, new agent invitation, a chat and membership removal. Confirm isolation using two browsers.

Stop writes and back up the entire workspace volume before upgrades. The directory database and all tenant databases must move together. For rollback, stop the stack and restore a tested backup alongside the matching image. Never commit workspace volumes or credentials.

## Limits

SQLite and in-process indexing suit a small single-host demonstration. Data is unencrypted at rest. Session expiry is eight hours. There is no MFA, password reset, central identity integration, tenant quota, external audit sink or load testing. Audit records are local and mutable. Revocation applies to subsequent requests. In-flight requests may finish. Arrange independent security review and recovery exercises before real use.

## GitHub handoff

The release includes LaunchDesk.bundle. From a folder containing the bundle, clone with `git clone LaunchDesk.bundle LaunchDesk`. Enter the clone, review tracked files and run the verification commands in README.md. To publish to an empty private repository, set origin to its URL and push main and the v6.0.0 tag. GitHub Actions is configured to run checks and build the image. The workflow does not deploy or contact model providers.
