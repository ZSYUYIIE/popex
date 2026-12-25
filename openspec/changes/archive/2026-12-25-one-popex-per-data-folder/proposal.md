## Why

Starting PopEx a second time by accident does harm, in three ways seen on one evening:

- The second one marks the jobs of the first as interrupted before it finds that the port is taken. A running analysis then ends as "interrupted by a server restart".
- When both are new, they compile librosa's inner loops into the same folder at the same moment. In five of five trials that left the compiled files damaged for good. Every process that reads them is killed by the system, so from then on every draft ends the server, until somebody deletes files inside the Python installation.
- Two that start together on new data trip over each other when they create the database, and one stops with a database error.

## What Changes

- A server holds a lock on its data folder for as long as it runs. A second one says in one sentence that PopEx is running already, and stops before it changes anything.
- librosa's compiled code goes into the data folder, under a lock of its own. An installation whose compiled files are damaged works again, since they are no longer read.
- The system gives both locks back however a server ends.

## Impact

- Affected specs: recording-intake
- Affected code: new `app/one_server.py` and `app/compiled_cache.py`; `app/main.py`, `app/config.py`
- After the update the first analysis compiles once more, about half a minute. In Docker the compiled code now survives in the data volume.
