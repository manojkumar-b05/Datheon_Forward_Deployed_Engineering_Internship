"""Creates the small sample PDF used by tests/demos:  python sample_data/generate_samples.py"""
from pathlib import Path

import pymupdf

out = Path(__file__).parent
pages = [
    ("Information Security Policy", "All employees must use multi-factor authentication for every corporate system. "
     "Passwords must be at least fourteen characters long and rotated when a compromise is suspected. "
     "Laptops must use full-disk encryption. Lost devices must be reported to the security team within one hour."),
    ("Incident Response", "Security incidents are classified as low, medium, high or critical. "
     "Critical incidents require notification of the security officer immediately and a post-incident review "
     "within five business days. Evidence must be preserved and handled according to the chain-of-custody procedure."),
    ("Data Retention", "Customer records are retained for seven years after contract termination. "
     "Backups are encrypted and stored in a separate region. Restricted documents may only be shared with "
     "named recipients approved by the data owner."),
]
doc = pymupdf.open()
for i, (title, body) in enumerate(pages, 1):
    p = doc.new_page()
    p.insert_text((50, 40), "ACME Corp - Confidential", fontsize=8)
    p.insert_textbox(pymupdf.Rect(50, 70, 545, 700), f"{title}\n\n{body}", fontsize=11)
    p.insert_text((280, 820), f"Page {i}", fontsize=8)
doc.save(str(out / "security_policy.pdf"))
