---
name: sounds
description: Turn the sounds Claude Code plays when it finishes or waits for the user on or off, play them as a test, or show whether they are on. Use when the user runs /fa-general:sounds.
argument-hint: "[on | off | test | status]"
disable-model-invocation: true
---

# Sounds

This plugin's hooks play one sound when Claude finishes a turn and another when it waits for the user (a permission prompt or a question). They are on from the moment the plugin is installed, so nothing has to be added to `settings.json`.

Run this with the Bash tool, with the user's word (`on`, `off`, `test` or `status`) as `<action>`. With no word, use `status`.

```
CLAUDE_PLUGIN_DATA="${CLAUDE_PLUGIN_DATA}" sh "${CLAUDE_SKILL_DIR}/sounds.sh" <action>
```

`on` and `off` apply at once, in every session and project on this machine, and survive plugin updates.

Tell the user the resulting state in a sentence. After `test`, ask whether they heard both sounds: the script can't tell if the volume is down or muted.

If the output has a `NOTE:` line, the user's own settings file has a sound hook too. Offer to remove that hook, and only edit the file after they agree, leaving its other settings alone.

If the user wants other sounds, or a sound at other moments, that isn't a setting here: the files are named in `sounds.sh` and the moments in the plugin's `hooks/hooks.json`. An installed copy is replaced on update, so such a change belongs in the plugin's repo.
