# EdgeSimPy.Logger

Keeps what belongs to each account: scenarios, runs and their results. Part of the [EdgeSimPy web system](https://github.com/ArielMAJ/EdgeSimPy.WEB.Sys).

The database only has **metadata**: names, counts, status, summaries and where the files are. The files themselves stay in the storage.

| Endpoint | What it does |
| --- | --- |
| `/scenarios` | Scenarios of an account |
| `/people` | Search of the accounts, for admins |
| `/runs` | Runs of an account, their status and summary |
| `POST /runs/{uuid}/claim` | Lets only one request start a run |
| `/algorithms` | Algorithms of an account. Their code is in `/algorithms/{uuid}/versions`, which never change |
| `/algorithms/{uuid}/publication` | Asks an admin to show an algorithm to everyone, with its paper |
| `/publications` | What is waiting for an admin, and the answers |
| `/algorithms/standard` | The ones that come with the system, which Orch reads from the repositories of their code. They are of nobody, and only admins change or hide them |
| `/closed-tips` | The tips of the app that each person already closed |
| `/{kind}/{uuid}/sharing` | Who can see an algorithm, a scenario or a run |

Requests need the `API-KEY` header. What belongs to an account also needs `X-OWNER-ID`, which the BFF sets after checking who is logged in. Never expose this service to browsers.

A run without news for `RUN_TIMEOUT_SECONDS` is shown as failed.

How the parts fit together: [docs/architecture.md](docs/architecture.md).

## Who sees what

Algorithms, scenarios and runs are private until their owner makes them public or shares them with some emails. `scope` says which ones to list: `mine`, `shared`, `public`, `available` (these three) or `everyone`, only for admins.

- What someone can't see answers 404, as if it didn't exist.
- Who can see something can use it in a run, but only its owner changes it. Admins see everything, and can only make it private again.
- Sharing a run shares its results, not the code or the scenario behind it.
- With `X-OWNER-EMAIL-PROVEN: false`, what was shared with that email stays closed.
- A run keeps the name and the version of its algorithm, even if it is deleted later.
- `is_instant` says whether services start at once, without download time. The repository of the code decides it, a copy is like the one it was made from, and a run is like its algorithm.

## Limits

An account that is not an admin can have `MAX_SCENARIOS` scenarios, `MAX_ALGORITHMS` algorithms and `MAX_SAVED_RUNS` runs, and have `MAX_RUNS_AT_ONCE` going. How many runs it can start depends on its credits, which [EdgeSimPy.Credits](https://github.com/ArielMAJ/EdgeSimPy.Credits) keeps. `MAX_RUNS_PER_DAY_OVERALL` is for all accounts together, and `MAX_ACCOUNTS` is how many can use the system.

The environment variables are the first values. Admins can change them at `/limits`, which applies to the next request and keeps who made each change. At `/grants` they can give one person limits of their own. One that is empty there follows the limit of everyone, also when it changes.

Each request holds a lock in the database from the moment it counts until its line is saved. So a thousand requests at the same time are decided one by one, before any file is saved or simulation starts.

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
