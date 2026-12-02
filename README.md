# pku-electricity

Query PKU dormitory electricity balance from the terminal, so your desktop won't die suddenly!!!

`electricity.sh` tries to reuse the cached session in `cookies.txt`; if missing or expired, it authenticates via IAAA using `login.py` and retries once.

## Setup

1. Clone or place this directory at `~/.local/share/pku-electricity`.
2. Install Python dependencies with [uv](https://docs.astral.sh/uv/):

   ```sh
   uv sync
   ```

3. Create `credentials.env` from the example and lock down its permissions:

   ```sh
   cp credentials.example.env credentials.env
   chmod 600 credentials.env
   ```

   Edit `credentials.env` with your PKU IAAA credentials (`PKU_USERNAME` and `PKU_PASSWORD`).

## Usage

Run directly:

```sh
~/.local/share/pku-electricity/electricity.sh
```

### Shell startup (`~/.zshrc` / `~/.bashrc`)

Add the following to `~/.zshrc` (for `~/.bashrc`, replace `print -u2` with `echo ... >&2`) to show the balance once per interactive shell session:

```zsh
# PKU electricity balance
if [[ -o interactive && -z ${PKU_ELECTRICITY_SHOWN:-} ]]; then
    export PKU_ELECTRICITY_SHOWN=1

    timeout 15s "$HOME/.local/share/pku-electricity/electricity.sh" ||
        print -u2 "PKU electricity balance unavailable."
fi
```
