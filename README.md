**:gb: English** · [:fr: Français](README.fr.md)

# Foundation Logger Client

A Python + PySide6 desktop client for viewing and controlling logs from
the [Foundation framework](https://github.com/pierre-quelin/Foundation).
The initial target is Foundation's [Sample](https://github.com/pierre-quelin/Sample) template application.

## Installation and launch

Python 3.10 or later is required.

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
python -m logger_client
```

After installation, the application can also be launched with:

```sh
logger-client
```

On Windows, activate the environment with `.venv\Scripts\activate`, then run
`python -m logger_client` or `logger-client`.

## Live connection

The client connects to the configured trace port and the next port for
commands. The default trace port is 8023. Traces and commands use UTF-8 text
over TCP; each command response ends with a line containing only `.`.

The console follows new traces while the view is at the bottom. Scroll up to
browse the history without being pulled back down; return to the bottom to
resume following. There is no automatic-scroll button. Only a recognized log
level name is colored; the rest of the line keeps the normal text color. The
right-hand panel groups local module and severity filters separately from the
per-module log levels sent to the remote logger. Module search helps navigate
long lists, and multiple modules can be selected.

Remote control is unauthenticated and traffic is unencrypted. Only enable the
logger server on trusted networks.

### Run the fake test server

From the repository root, in a terminal:

```sh
PYTHONPATH=src:tests .venv/bin/python -m fake_foundation_server
```

The server prints its selected ports. Enter `127.0.0.1` and the trace port in
the client; it then emits sample traces once per second. The command channel
supports `gll`, `sll <module> <level>`, and `help`. Press `Ctrl+C` to stop the
server. Configured log levels are simulated: `Off` suppresses traces from that
module, and severity thresholds filter less severe traces. This fake server is
for development only and is not installed with the application.

## License

This project is licensed under the [MIT License](LICENSE), the same license as
Statemachine Designer.
