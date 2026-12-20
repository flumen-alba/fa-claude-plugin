# fa-claude-plugin

A local Claude Code marketplace (`flumen-alba`) that contains one plugin, `fa`.

## Layout

```
.claude-plugin/marketplace.json   # marketplace manifest
plugins/fa/.claude-plugin/plugin.json
plugins/fa/agents/                # subagents (*.md)
```

## Install (once per machine)

```
claude plugin marketplace add C:/code/com-github-org-flumen-alba/fa-claude-plugin
claude plugin install fa@flumen-alba --scope user
```

The plugin loads in place from this folder. After editing, run `/reload-plugins`
in a session, or start a new one.

Validate with `claude plugin validate .`
