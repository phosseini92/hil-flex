# Publishing v0.5.2

Target: existing public repository https://github.com/phosseini92/hil-flex (main). The previous v0.4.0 release is preserved. Do not create a second repository or rewrite Git history. Confirm attribution, rights and licensing before pushing.

1. Clone into a clean directory; create a new release-candidate branch from current main. Replace its tracked working-tree snapshot with this archive's contents, including dotfiles. Review the full diff; older code/output files excluded from this preview remain available in the earlier commit and v0.4.0 release. Do not force-push. Run local tests and sample verification; commit and push the review branch, then open a PR into main. Verify all three CI jobs before merging.
2. After merging, enable GitHub Pages in Settings > Pages > Deploy from a branch > main > /docs. The self-contained entry point is docs/index.html (identical to demo/index.html); .nojekyll disables Jekyll. Verify the URL displayed by GitHub and actually interact with the demo.
3. Link GitHub to Zenodo and enable the exact repository before publishing the release. Check whether v0.4.0 already has a Zenodo record; use the existing software version lineage where available. Check the v0.5.2 tag and release do not already exist. Publish a normal tagged release v0.5.2, clearly titled Research Preview; do not imply stable operational software. Review the Zenodo-generated record and version DOI. If manual upload is required, avoid creating a duplicate record for the same version.
4. Only after checking the actual DOI and release URL, update citation links and application materials. Do not modify the archived tag or invent a DOI. Use a later metadata-only commit as appropriate.

Official documentation: https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site ; https://help.zenodo.org/docs/vcs/enable-repository/ ; https://help.zenodo.org/docs/vcs/archive-software/vcs-upload/ .
