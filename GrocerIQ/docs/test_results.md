# Test and verification record

## Backend
The API integration suite was run with `python -m pytest -q` from the backend directory. Result: **12 passed**.

The suite covers health, product search, known-user recommendations, cold-start fallback, empty and valid basket requests, invalid product IDs, model metrics, feedback persistence, product similarity, explanations, custom basket recommendations and dataset coverage reporting.

## Manual smoke checks
- `GET /health` returned model loaded, 49,688 products and 69,220 customers with observed prior histories.
- Popular product recommendation endpoint returned catalogue entries.
- The backend API was started locally and the frontend API endpoints were exercised.

## Frontend
The frontend TypeScript/JSX files were syntax-transpiled, but a full Next.js production build was not verified in the creation environment because npm registry access failed. Run `npm install && npm run build` after cloning.

## Cloud deployment
No public deployment is claimed. Vercel/AWS credentials and account authorization are required. Verify the live frontend and API URLs after deployment.
