# Deploy V1.5 to Streamlit Community Cloud

This folder is ready to upload to GitHub and deploy on Streamlit Community Cloud.

## Fast path

1. Create a GitHub repository and upload the contents of this folder to the repository root.
2. Make sure these files are visible in the repo root:
   - `app.py`
   - `requirements.txt`
   - `govauctions_client.py`
   - `market_comps.py`
   - `valuation.py`
   - `demo_data.py`
3. Do **not** upload a real `.env` or `.streamlit/secrets.toml`. The included `.gitignore` blocks them when using Git normally.
4. Go to Streamlit Community Cloud and click **Create app**.
5. Select your GitHub repository and branch.
6. Set the app file / entrypoint to `app.py`.
7. Open **Advanced settings**.
8. Leave Python at the current Community Cloud default (Python 3.12 is compatible with this app).
9. In **Secrets**, paste the contents of `STREAMLIT_SECRETS_COPY_THIS.txt` after replacing the GovAuctions API key placeholder.
10. Click **Deploy**.

You will receive a permanent URL ending in `.streamlit.app`.

## Easiest way to share with one person

Use Streamlit's built-in private sharing:

- Keep the app private.
- Open the app's **Sharing** settings.
- Add the other person's email as a viewer.

They sign in to view it, and your GovAuctions API key remains server-side.

## If you want anyone with the link to use it

You can make the app public in Streamlit's Sharing settings. If you do this, it is strongly recommended to set an `APP_PASSWORD` in Streamlit Secrets so random visitors cannot consume your GovAuctions API quota.

Example Secrets:

```toml
GOVAUCTIONS_API_KEY = "your-real-key"
CLOUD_DEPLOYMENT = true
APP_PASSWORD = "a-password-you-share"
```

Do not put those values directly in `app.py`, GitHub, README files, screenshots, or chat messages.

## What is different in cloud mode

V1.5 deliberately does **not** save everybody's marketplace comps into one server file. Each visitor gets a separate session comp store.

- Use **Comp data -> Export comps JSON** to save your research.
- On a later session, use **Import comps JSON** to restore it.
- Local Mac mode still uses `comp_store.json` for persistence.

## Updating the app later

When you upload/commit a newer version of the files to the connected GitHub repository, Streamlit Community Cloud redeploys from that repository. Your secrets are configured separately in Streamlit and should not need to be committed to GitHub.
