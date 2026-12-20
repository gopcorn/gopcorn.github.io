# Gopcorn Kernel Documentation

The documentation site of the [Gopcorn kernel](https://github.com/gopcorn/kernel): [gopcorn.github.io](https://gopcorn.github.io).

## Update the documentation

The pages in `content/` are the documentation. Edit them here. The page versions (`content/versions.md`) lists the newest release of each module: update it after each release.

1. Edit the pages in `content/`.
2. Look at the site:

   ```sh
   hugo server
   ```

3. Commit and push to `main`. GitHub Actions builds the site and publishes it.

The tutorial (`content/reference/`) builds one project, a shop, in the default layout (a features process next to the ready-made kernel). Run every code block against the released modules before you publish a change to it. Keep `SKILL.md` in the kernel repository in step with these pages.

## Writing rules

All text in the docs uses ASD-STE100 Simplified Technical English. Read [`STE.md`](STE.md) before you write. It has the limits for sentences and paragraphs, the project word list and a checklist.

Run the checks before you open a pull request:

```sh
python3 scripts/ste-check.py                    # all pages
python3 scripts/ste-check.py content/design.md  # one page
python3 scripts/ste-code-guard.py origin/main   # no code block changed
```

The workflow `.github/workflows/ste.yml` runs the same checks on each pull request. An error fails the check. To keep a rare exception, put `<!-- ste-ignore: reason -->` on the line before the text, and give the reason.

The code-block check fails when a pull request changes a fenced code block. If you must change one, for example for a new version number, add the label `code-change` to the pull request.

The script finds what a script can find. It does not check the full STE dictionary or the meaning of a sentence. A person must read each change.

## Versions of the docs

The docs are about one version of the kernel, written as major.minor (`current` in `data/versions.yaml`). The top bar shows it. The newest docs are at the root of the site. Older versions are published under `/vX.Y/`, and the version menu in the top bar lists them: the current version first, then the older ones, newest first.

Publish a new version of the docs, for example when kernel 1.8 is released:

1. Keep the docs of the old version: tag the last commit that is about it and push the tag.

   ```sh
   git tag docs/v1.7 <commit>
   git push origin docs/v1.7
   ```

2. In `data/versions.yaml` set `current: "1.8"` and add `"1.7"` at the top of `previous`.
3. Change the pages for 1.8, and set the version text on the home page (`content/_index.md`) and the minimum versions in `content/versions.md`.
4. Commit and push to `main`. The workflow builds the current docs and each tagged version (`scripts/build.sh`).

To look at the whole site on your computer, run `scripts/build.sh` and open `public/`. A fix to an old version goes in as a new commit on a branch from its tag. Move the tag with `git tag -f docs/v1.7 <commit>` and push it with `--force`.
