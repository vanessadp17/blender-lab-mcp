# 0047. Name templates

- Status: Superseded by 0057
- Date: 2026-12-12
- Implemented: No
- Commits: none

## Context

Images in a dataset are called `<project>_<dataset>_img_<number>` (0046). Someone who only wants other names has to write a layout script that repeats the default layout. A name is a small choice and should be a setting.

## Decision

A later version adds an `img_name` setting that holds a template, kept with the existing command: `blab config set img_name "image_{#}"`. There is no second command for it, because `config set` already checks and stores every setting.

The template is a Python format string. `{#}` is the image number, and `{project}` and `{dataset}` can be used too. Formats such as `{#:04d}` work without extra code. `{#}` is required, or every image would have the same name. Unknown placeholders and characters that are not safe in file names are refused when the setting is stored. The result is what a layout receives as `render.name`, so user scripts follow it too.

Dataset names and the folder names of the default layout can get templates in the same way. Anything a template cannot say stays with layout scripts.

## Consequences

Simple wishes need no Python. The template has to be quoted in most shells because of the braces. Changing it halfway through a dataset gives that dataset two kinds of names, but numbers keep counting, so no image is overwritten.
