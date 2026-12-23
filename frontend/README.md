# GrindMate.AI frontend

Plain HTML, CSS and JavaScript modules. No packages and no framework; Node 18+ builds the pages.
It replaces `leetcode-tracker-frontend/`, which is kept so you can switch back.

## Run it here

Start the backend on port 8000, then:

    npm run dev        # http://localhost:5173

To use another backend: `VITE_API_URL=http://localhost:9000 npm run dev`. The backend must list the
site's address in `FRONTEND_ORIGINS`. Run the command again after changing a file.

## Put it online (Vercel)

1. Deploy the backend first. This site calls `/timer/reset`, which older backends don't have.
2. In the Vercel project, set **Root Directory** to `frontend` and turn off any build command override. `vercel.json` has the rest.
3. Keep `VITE_API_URL` set to the backend's address. The build stops with a message if it is missing.

To go back, set Root Directory to `leetcode-tracker-frontend` again.

## Where things are

| Path | What |
| --- | --- |
| `pages/` | Writes the public pages: home, help levels, sign up and so on |
| `src/app/` | The app behind `/app/`: route, questions, workspace, analytics, profile, admin |
| `src/assets/js/api.js` | Every call to the backend |
| `src/lib/` | Shared parts: router, dialogs, tabs, saved drafts, example content |
| `vercel.json` | Hosting, and where the old site's addresses now lead |

Drafts, notes and tutor conversations are stored in the browser, one set per account. Solved marks, time, help levels and settings are stored by the backend.
