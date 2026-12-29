"""Presentation only. No recipient, trigger, token or delivery-state behavior."""

from html import escape


def render_email(body):
    content = escape(body).replace("\n", "<br>")
    return (
        '<!doctype html><html lang="en"><head><meta name="viewport" content="width=device-width, initial-scale=1">'
        '<meta charset="utf-8"><title>VendorGuard application update</title></head>'
        '<body style="margin:0;padding:24px 12px;background:#0b1120;color:#edf2fa;font-family:Arial,sans-serif;">'
        '<table role="presentation" style="width:100%;max-width:600px;margin:0 auto;border-collapse:separate;border-spacing:0;">'
        '<tr><td style="padding:22px 26px;background:#142139;border:1px solid #2a3b59;border-radius:16px 16px 0 0;">'
        '<div style="font-size:21px;font-weight:700;color:#f1f5ff;">VendorGuard</div>'
        '<div style="font-size:11px;letter-spacing:2px;color:#9fbaff;margin-top:8px;">APPLICATION UPDATE</div>'
        '</td></tr><tr><td style="padding:28px 26px;border:1px solid #2a3b59;border-top:3px solid #5688ff;'
        'border-radius:0 0 16px 16px;background:#111c2e;font-size:14px;line-height:1.8;overflow-wrap:anywhere;">'
        + content
        + '</td></tr><tr><td style="padding:18px 10px;color:#9eacc3;font-size:12px;line-height:1.7;text-align:center;">'
        "Your vendor onboarding workspace. Keep your tracking credentials private."
        "</td></tr></table></body></html>"
    )
