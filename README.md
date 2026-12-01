# Work Order Summarizer

Compiles technical work-order notes into plain-language summaries for non-technical customers and sends them via email (SMTP) and SMS (Twilio).

Built with Python 3 standard library only — no third-party dependencies required.

## Quick Start (Dry Run)

```bash
python3 summarizer.py --file sample_notes.txt --customer "Jordan" --order-id "WO-104" --dry-run
```

## Sending Email & SMS

Set the environment variables for your providers, then pass `--email` and/or `--phone` without `--dry-run`:

```bash
export SMTP_HOST="smtp.gmail.com"
export SMTP_PORT="587"
export SMTP_USER="you@example.com"
export SMTP_PASS="your-app-password"
export FROM_EMAIL="you@example.com"

export TWILIO_ACCOUNT_SID="AC..."
export TWILIO_AUTH_TOKEN="..."
export TWILIO_FROM_NUMBER="+15550001111"

python3 summarizer.py \
  --file sample_notes.txt \
  --customer "Jordan" \
  --order-id "WO-104" \
  --email "jordan@example.com" \
  --phone "+15559876543"
```

## Run Tests

```bash
python3 -m unittest discover -v
```
