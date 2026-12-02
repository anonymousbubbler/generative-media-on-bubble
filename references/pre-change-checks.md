# Check a change before editing Bubble

The assistant reviews each proposed Bubble MCP write against the requested app, branch and scope. A local pre-tool hook lets that exact call through once. Reading the editor and checking issues still work without preparing a change. The checker runs locally with Python 3.8+ on macOS, Linux or WSL. It calls neither Bubble nor fal.

## Activate it once

**Working in a clone of this repository:** open that directory as your project. Review the project hook in Claude Code or local Codex and trust it if it matches the scripts you inspected. Restart the session or reload hooks as your client requires. The project configurations are included in the clone. [Claude Code hooks](https://code.claude.com/docs/en/hooks) · [Codex hooks](https://developers.openai.com/codex/hooks/)

**Using the skill from another project:** run the command below from the project where the assistant will work. Choose `claude` or `codex`. It prints a project-specific registration. Merge its entry into the existing `hooks.PreToolUse` array in `.claude/settings.local.json` or `.codex/hooks.json`, keeping other hooks. Review and reload the registration. If you move the checkout, generate the registration again.

```sh
python3 /absolute/path/to/generative-media-on-bubble/scripts/hook_config.py codex --project .
```

The defaults cover `mcp__bubble__…` and `mcp__codex_apps__bubble_…`. If your Bubble MCP connection uses a different dedicated server name, pass `--server YOUR_ALIAS` to the generator and to `prepare`. Use the tool name your client actually emits.

**Verify interception without changing anything.** Ask your assistant to call Bubble's read-only `check_app_name` with `{"name":"bubble-preflight-hook-check"}`. An active hook refuses this one reserved probe with **“Probe intercepted. The Bubble pre-change hook is active.”** An availability result means the call reached Bubble. Check the trust settings and server name before relying on automatic blocking.

## Before each write

1. Read the affected Bubble nodes and current branch. Use the user's existing authorization to identify the intended change. Keep a recoverable before-state or savepoint. When creating the first savepoint, the inspected before-state is sufficient.
2. Assemble the following JSON with the **exact upcoming tool call**. Supply actual inspection evidence in `before` and a concrete readback or preview test in `verify`. Derive the applicable checks from the operation, including operations inside `apply_changes`. Keep credentials and customer data out of notes. The example below illustrates a rename in a fictional development app.

```json
{
  "target": {"appname": "sample-video-studio", "appVersion": "test"},
  "mode": "general",
  "intent": "Rename the saved-video player in the requested studio page.",
  "before": "get_node returned the existing player element named Video A.",
  "verify": "Check the editor name on the node returned by rename_node, then open the studio preview and play the saved clip.",
  "checks": {},
  "calls": [{
    "tool_name": "mcp__bubble__rename_node",
    "tool_input": {
      "appname": "sample-video-studio", "appVersion": "test",
      "nodeId": "example-player", "name": "Saved video"
    }
  }]
}
```

3. Feed the review to the checker on standard input. Run it with the **same project directory** as the hook. In the example, `review.json` is a local scratch file. The assistant can also pipe JSON directly to avoid leaving a copy.

```sh
python3 /absolute/path/to/generative-media-on-bubble/scripts/bubble_preflight.py prepare --project . < review.json
```

4. Submit the matching call through Bubble MCP. The host runs the hook automatically. A changed branch, argument, tool name, or batch order needs a fresh review. Reordering keys in a JSON object is fine. Prepare dependent calls after Bubble returns their actual IDs. If a write times out, re-read Bubble before retrying.
5. After editing, perform the recorded verification. A passed preflight means the proposed change matched the reviewed input. Bubble still validates the request and enforces editor permissions.

## Which checks apply?

Set `mode` to `general`, `showcase` or `live-generation`. Add a short, specific evidence string for each applicable key in `checks`. The [structured rules](bubble-write-rules.json) list the recognized tools, their groups, the permitted batch operations and the plugin's known generation actions.

| Key | What the assistant verifies before applying the edit |
| --- | --- |
| `workflow` | For a general workflow edit, inspect the trigger, conditions, effects and retry behavior. |
| `showcase` | For a showcase workflow, identify the saved file and verify the visitor can only use local controls or preview states. Known BYOK submit, refresh and cancel actions are blocked in this mode, including inside batches. |
| `generation` | For a live-generation workflow or recognized submit action, verify the model and inputs, private server-side key, ownership checks, duplicate-submit handling, and whether any paid test is authorized. Wiring a workflow and running a paid test are separate decisions. |
| `privacy` | Identify whose records, fields or API access could change. Check the actual rule or API configuration and keep secrets private. |
| `records` | Verify the environment, data type, ownership and affected records. Use a fixture when testing permits it. |
| `destructive` | Identify exactly what will be removed, restored or undone, what authorization covers it, and the available recovery path. |
| `external` | Verify the intended plugin, destination, file or external request, including any cost or disclosure. |
| `branch` | Identify the app or branch being created or removed. For `create_branch`, set `target.sourceBranch` to the actual `from` (defaults to `test`). For `delete_branch`, set `target.deleteBranch` to the exact branch name. |
| `live` | Identify the user's authorization for this exact live change. Ordinary development authorization covers the selected development branch. |

Multiple checks can apply. A missing `appVersion` in the tool input targets Bubble's default `test`; the review must still explicitly name its branch. Use `test` for the initial target of `create_app`. New Bubble tools or unrecognized batch operations are blocked until their published behavior is classified in the rules.

## What the hook enforces

The checker verifies scope, required evidence fields, the exact call and the recognized operations. Assessing whether an ownership rule is correct or a budget was actually granted requires inspection and judgment. Keep Bubble privacy rules and server-side authorization in the app.

Each prepared call has one local, single-use permit valid for an hour, including when several workers try the same call. A reviewed set is validated before permits are issued. The local `.fal-bubble/preflight/` directory contains hashes and timestamps. A fresh review does not revoke other unused permits; remove that directory after finishing a change set if any calls were abandoned. Keep it out of version control.

**Hosted ChatGPT, web editors and other clients:** attaching the skill as a file does not install a local hook. Follow the same structured review before each write. If a shell is available but hooks aren't, run `prepare`, then feed the exact `{"hook_event_name":"PreToolUse","tool_name":"…","tool_input":{…}}` to `bubble_preflight.py hook --project .` immediately before calling the tool. If the user requires enforced blocking, keep the session read-only until the harmless probe passes in a hook-enabled client. Manual editor changes, external API callers and other sessions are outside this local hook.
