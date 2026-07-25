# bavcheck.github.io

Public legal + privacy site for the BavCheck iOS app (Privacy Policy, Terms of Use).

**These pages are generated from the app's Swift source — do not hand-edit the HTML.**
The canonical text lives in the app repo:

- `ios/Features/Profile/PrivacyPolicyView.swift`
- `ios/Features/Profile/TermsOfUseView.swift`

To update after changing the app's legal copy, rerun the generator and push:

```bash
python3 build.py --app /path/to/BavCheck
git add -A && git commit -m "Regenerate legal pages" && git push
```

Hosted via GitHub Pages. App Store Connect Privacy Policy URL points at `privacy.html`.
