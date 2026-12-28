# Hercule development
Build backend first. Keep logic modular, typed and testable. Preserve user changes and repository configuration. Test continuously and resolve failures. Use real tool executions with simulated data when appropriate. Respect each stage's scope.

## Autonomous Git workflow
Create incremental local commits throughout implementation as soon as a cohesive unit is verified. Use judgment and conventional messages. Do not batch a whole stage into one commit or commit every trivial edit. Separate unrelated changes, fixes and improvements where appropriate. No approval is needed per commit. Inspect staged changes. Never commit secrets, credentials, actual environment files or generated databases. Keep .env.example placeholder-only. Never rewrite history or force push. Push only on explicit instruction.
