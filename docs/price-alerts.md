# Price alerts ("Notify me") – setup

Butyfy stays a free static site on GitHub Pages. The dynamic part (accounts + alerts) uses two free services:

- **Supabase** (free plan: 50,000 monthly users, 500 MB database): email + password accounts and the `price_alerts` table. Passwords are hashed by Supabase; Butyfy never sees them.
- **Resend** (free plan: 3,000 emails a month, 100 a day): sends the price-drop emails from alerts@butyfy.com.

Until the settings below exist, the bells stay hidden and nothing changes on the site.

## 1. Supabase (about 10 minutes)
1. Go to supabase.com, sign up (free), and create a project called `butyfy` (region: East US). Save the database password somewhere safe.
2. **SQL Editor** > New query > paste all of `supabase/price-alerts.sql` > **Run**.
3. **Authentication > Sign In / Providers > Email**: keep Email on, turn **Confirm email OFF** (visitors are logged in straight away, as Emad asked).
4. **Authentication > URL Configuration**: Site URL `https://butyfy.com`, and add `https://butyfy.com/alerts.html` under Redirect URLs (for "Forgot password?").
5. **Project Settings > API Keys**: copy the **Project URL** and the **anon / publishable** key (public, safe in the page) and the **service_role / secret** key (private).

## 2. Resend (about 10 minutes)
1. Go to resend.com, sign up (free). **Domains > Add domain** > `butyfy.com`.
2. Add the DNS records Resend shows (usually 3: MX + TXT for `send`, TXT `resend._domainkey`) in GoDaddy > DNS, then press **Verify**.
3. **API Keys > Create** (sending access) and copy it.
4. Optional, recommended: in Supabase **Authentication > Emails > SMTP Settings** turn on custom SMTP: host `smtp.resend.com`, port `465`, user `resend`, password = the Resend API key, sender `alerts@butyfy.com`. Password-reset emails then come from Butyfy and aren't limited to a few per hour.

## 3. GitHub (repo Settings > Secrets and variables > Actions)
- Variables: `SUPABASE_URL` (Project URL), `SUPABASE_ANON_KEY` (anon/publishable key).
- Secrets: `SUPABASE_SERVICE_KEY` (service_role/secret key), `RESEND_API_KEY`.
- Optional variable: `ALERT_FROM` (default `Butyfy <alerts@butyfy.com>`).

The next build switches the bells on. Every daily build (09:00 UTC) then runs `scripts/price_alerts.py`: one email per person per day, listing every followed product whose lowest price fell at least 1% under the price they saw (or under the price in their last email).

## How it works
- `static/alerts.js`: "Notify me" beside the heart on every card and product page, the "Set a price alert" button in the price box, the sign-in box (opens only on a tap), and `/alerts.html` (My alerts, log out, new password).
- One form: a new email creates an account, a known email logs in. Login stays on the device.
- Row level security: each visitor can only read and change their own alerts. Max 200 alerts per account.
