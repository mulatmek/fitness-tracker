# Workspace security rules

- Keep credentials and private data out of source, Git, logs, screenshots, and chat. Use local environment variables or an approved secret store. Use placeholders in shared examples and ignore local secret files in each repository.
- Verify that credentials and private data are excluded before committing or sharing changes. If a credential was exposed, alert me privately and revoke or rotate it promptly with the required access and authorization.
- Give tools and services only the permissions they need. Get my explicit approval before sending private code or data to an external service or granting new access.
- Validate untrusted input and enforce authentication and authorization on the server where applicable. Use dummy data and credentials in tests.
- Prefer existing dependencies. When adding one, check its source, maintenance status, license, and known vulnerabilities.
- Report suspected vulnerabilities to me privately with the affected project, likely impact, and suggested fix. Keep credentials and private data out of the report.
