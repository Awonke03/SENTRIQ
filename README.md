# SENTRIQ
Financial crime intelligence research prototype, built with Flask and vanilla JavaScript. Synthetic data by default. Scores combine robust relative volume anomaly and activity heuristics; they are not fraud probabilities.

## Local run
```sh
pip install -r requirements.txt
flask --app app run
```
Open http://localhost:5000.

## Vercel
Import this repository, choose Flask framework, root directory `./`, leave build and install commands at defaults. No environment variables needed. Health endpoint: `/api/health`.

## CSV
Header: `id,from,to,amount,time`. Unique transaction IDs, positive finite amounts, ISO timestamps. Up to 10,000 rows and 2 MB request size. Amounts are assumed to be ZAR. Imports are processed on the server and held in browser memory for the session; no persistent storage. Use synthetic or authorised non-sensitive data only.

## Scope
Account network, transaction ledger, CSV import/export, risk evidence. No authentication, trained GNN, production AML decisions or persistent database. Deployment and browser tests remain to be completed.

## Enterprise console
Twelve workspaces: overview, transactions, directed network, flows, account profiles, AML indicators, risk evidence, local cases, model status, reporting, data management and settings. Network search is bounded to 45 displayed accounts and two hops. Triangle detection is bounded and structural, not temporal fund tracing. Cases use browser localStorage, not a shared database. No trained neural model. No confidential data. Browser and deployment validation pending.
