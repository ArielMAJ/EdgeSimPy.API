# EdgeSimPy.API

Runs simulations with [EdgeSimPy](https://github.com/ArielMAJ/EdgeSimPy). Part of the [EdgeSimPy web system](https://github.com/ArielMAJ/EdgeSimPy.WEB.Sys).

- Every simulation runs in **its own process** (`python -m src.simulation.worker`), because EdgeSimPy keeps its state in globals. Many can run at the same time without affecting each other.
- Big files never pass through the API. It gets a **link** to the scenario, downloads it, and uploads the results to other links.
- It tells the Logger when a run starts, ends or fails.

| Endpoint | What it does |
| --- | --- |
| `GET /simulation/algorithms` | Lists the algorithms that come with the system, with their code |
| `POST /simulation/algorithms/check` | Says what stops some code from running here, and where |
| `POST /simulation/runs` | Starts a run |

Each run writes two compressed JSON files: `trace.json.gz`, with what happened in every step, for the viewer, and `metrics.json.gz`, with the raw EdgeSimPy metrics.

It only downloads from and uploads to the hosts in `STORAGE_HOSTS`. On Vercel the function answers when the run ends, so a run can't take longer than its time limit. Elsewhere it answers at once and runs in the background.

The algorithms that come with the system are in `src/esp_algorithms`, one file each. People can also send their own, in the same format: a file with a function `algorithm(parameters)`, which runs in every step.

Only code of this project goes there. Thea, Argos and Faticanti are adapted from code under the GPL-3.0, so they are in [EdgeSimPy.Algorithms](https://github.com/ArielMAJ/EdgeSimPy.Algorithms), and arrive here like the code of people. When the code of one changes, its `version` in `src/esp_algorithms/__init__.py` goes up, and the system keeps the earlier one in its history.

### Earlier versions

Versions from 1.0.0 to 2.3.1 have Thea in `src/esp_algorithms`, which comes from [paulosevero/thea](https://github.com/paulosevero/thea), by Paulo Severo, under the [GPL-3.0](https://github.com/paulosevero/thea/blob/main/LICENSE). Who uses one of them has to follow that license. The version here has none of that code.

How the parts fit together: [docs/architecture.md](docs/architecture.md).

## The code of people

It is never run by this service, which has keys and reaches the others. It goes through:

1. **A check** (`src/simulation/checker.py`), which reads the code without running it and refuses modules and names that reach the machine. It is for clear answers, as Python can always be tricked from inside.
2. **A sandbox**, chosen by `SANDBOX`:
   - `vercel`, online: a new virtual machine for each run, with no network, destroyed at the end. The first run prepares one with the simulator, and the others start from its copy.
   - `service`, for development: the same image running `python -m src.sandbox.server`, in a container with no network other than this service, no keys and a read-only disk. Set `SANDBOX_URL`.
   - `none`: refuses them. It is what happens when nothing is set.
3. **A guard inside the process** (`src/simulation/person_code.py`), which refuses files, network and other programs.
4. **Doubt**: the sandbox only gets the code and the scenario. Its answer is limited in size, checked field by field, and saved by this side, so the code never sees the links of the files.

## Installation and Setup

### Prerequisites

These can be installed using package managers like `apt`, `brew`, or `choco`. See the respective websites (or Google Search) for installation instructions.

- Python 3.9+ (required; use `pyenv` for managing Python versions);
- pyenv (optional, for managing Python versions);
- Docker Compose (optional, highly recommended, for easily running database locally);
- Poetry (optional, highly recommended, for dependency management);
- Makefile (optional, highly recommended, for simplified commands);
- Git (optional, for version control).

### Steps

See Makefile for a list of available commands and their descriptions. You can also run `make help` or, optionally just `make`, to see the available commands.

These steps assume you have `make` installed. If you don't have it, copy and run the commands in your terminal instead.

1. **Clone the Repository**

   ```bash
   git clone https://github.com/ArielMAJ/ARTA.SSO.git
   cd ARTA.SSO
   ```

2. **Set Up Environment Variables**

   Copy the example environment file and modify it as needed. If you use docker compose for running the database locally, you can keep the default database values. See [this link](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/#handle-jwt-tokens) for more information on setting up JWT `SECRET_KEY`.

   ```bash
   cp .env.example .env
   ```

3. **Install Dependencies**

   - Using Poetry:

     ```bash
     make install
     ```

   - Using pip:

     ```bash
     pip install -r requirements.txt
     ```

4. **Database Setup**

   Start the Postgres database using Docker Compose:

   ```bash
   make up-database
   ```

   Run migrations to set up the database:

   ```bash
   make migrate
   ```

5. **Run the Application**

   Start the FastAPI server:

   ```bash
   make run
   ```

   - The FastAPI server will be available at `http://localhost:3000`.
   - API documentation can be accessed at `http://localhost:3000/docs`.

## Testing

Running automated tests:

```bash
make test
```

## Writing your own code

You can use this repository as a template for your own projects. You can start by modifying the existing code or adding new files as needed, using the existing ones as example or reference of how to structure your code. Make sure to try to follow the same folder/file structure and conventions to keep the codebase clean and organized.

---

Pre-commit hooks are set up to run automatically before each commit. They will check for code formatting, linting, and other issues. You can also run them manually with:

```bash
make pre-commit
```

---

For changes to the database, you can follow these steps:

1. Make changes to the database models in `api/database/models`.
2. Make sure new models are imported in `api/database/__init__.py`.
3. Create a new revision:
   ```bash
   make revision
   ```
4. Check the new revision file created in `api/database/alembic/versions` and make sure it reflects the changes you expect.
5. Apply the migration to your database (the database needs to be running and available):
   ```bash
   make migrate
   ```

You can also undo the last migration with:

```bash
make downgrade
```

## Deployment

This template is set up to be easily deployed to Vercel. Vercel provides easy, free, deployment/hosting of web applications and databases. You can also setup the database with a couple click and it should be just a matter of just setting up the environment variables in the Vercel dashboard and deploying the application with a few clicks.

## Contributing

Feel free to contribute to this project. You can open issues for bugs or feature requests, and submit pull requests for improvements or fixes. Make sure to follow the existing code style and conventions. Also, make sure to run the pre-commit hooks before submitting a pull request. If you have any questions, feel free to ask.
