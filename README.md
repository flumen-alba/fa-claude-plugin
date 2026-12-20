# fa-claude-plugin

A Claude Code marketplace (`flumen-alba`) that contains one plugin, `fa`.

## Install

From a terminal:

```
claude plugin marketplace add flumen-alba/fa-claude-plugin
claude plugin install fa@flumen-alba
```

Or inside a Claude Code session:

```
/plugin marketplace add flumen-alba/fa-claude-plugin
/plugin install fa@flumen-alba
```

`flumen-alba/fa-claude-plugin` is shorthand for
https://github.com/flumen-alba/fa-claude-plugin. The full URL works too.

The plugin installs at user scope by default, so it is available in every
project. To enable it only for one repository, add `--scope project` (shared
through `.claude/settings.json`) or `--scope local` (just you).

Check that it installed with `claude plugin list`.

## Update

```
claude plugin marketplace update flumen-alba
claude plugin update fa@flumen-alba
```

Then run `/reload-plugins` in a session, or start a new one.

## Uninstall

```
claude plugin uninstall fa@flumen-alba
claude plugin marketplace remove flumen-alba
```

## Layout

```
.claude-plugin/marketplace.json        # marketplace manifest
plugins/fa/.claude-plugin/plugin.json  # plugin manifest (bump "version" on release)
plugins/fa/agents/                     # subagents (*.md)
```

## Developing the plugin

Use a local clone in place of the GitHub copy, so your edits take effect
without pushing:

```
git clone https://github.com/flumen-alba/fa-claude-plugin
claude plugin marketplace add ./fa-claude-plugin
claude plugin install fa@flumen-alba
```

A marketplace added from a local path loads the plugin from your clone, with
no copy. After editing, run `/reload-plugins` or start a new session.

Only one marketplace named `flumen-alba` can be registered at a time. To switch
between the GitHub and local copies, run
`claude plugin marketplace remove flumen-alba` and add the other one.

To try changes for a single session without installing:
`claude --plugin-dir ./plugins/fa`.

Validate before pushing: `claude plugin validate .`

When you release, bump `version` in `plugins/fa/.claude-plugin/plugin.json`.
GitHub installs cache each version separately.
