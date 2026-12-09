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
