# Gopcorn Kernel Documentation

The documentation site of the [Gopcorn kernel](https://github.com/gopcorn/kernel): [gopcorn.github.io](https://gopcorn.github.io).

## Update the documentation

The pages come from `Docs.md` in the kernel repository. Do not edit the generated pages by hand. Each generated page has a comment that says so.

1. Edit `Docs.md` in the kernel repository.
2. In this repository, make the pages again. The command also reads the newest release tag of each module and writes the versions page:

   ```sh
   python3 scripts/sync_from_kernel.py ../kernel
   ```

3. Look at the site:

   ```sh
   hugo server
   ```

4. Commit and push to `main`. GitHub Actions builds the site and publishes it.

The home page (`content/_index.md`) and the menu (`hugo.toml`) are not generated. Edit them here.
