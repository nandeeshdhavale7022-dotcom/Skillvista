# SkillVista React Analytics

This React + TypeScript frontend uses the Flask analytics routes in the parent project.
It also displays PCA results from the bundled `dataset/essential_skills_standardized.csv`
as a supplementary view, without changing the active placement dataset.

## Development

From the project root:

```powershell
npm --prefix frontend install
npm --prefix frontend run dev
```

Open the Vite URL printed in the terminal. The Vite proxy forwards analytics and login requests to Flask at `http://127.0.0.1:5000`. Keep `VITE_API_BASE_URL` empty to use same-origin requests through that proxy.

## Production build

```powershell
npm --prefix frontend run build
```

Vite writes the build and manifest to `static/analytics-app`, which Flask serves at `/analytics-app`. The build directory is generated and ignored by Git.
