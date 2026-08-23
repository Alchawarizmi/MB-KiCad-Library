# Recommended GitHub repository controls

Automation only protects the library if failed checks cannot be bypassed accidentally. After pushing the repository to GitHub, configure a branch ruleset for the default branch.

Recommended controls:

- Require the `Policy + KiCad 10 validation` status check before merge.
- Do not make `Upstream KLC advisory` required initially; it intentionally tracks the current upstream KLC and may introduce new style findings without a library defect.
- Block force pushes and branch deletion on the default branch.
- For team use, require pull requests and at least one review for footprint/pinout changes.
- Protect `v*` release tags from deletion or rewriting.
- Restrict release tags to SemVer-style `vMAJOR.MINOR.PATCH` names. The release workflow validates the tag again before building.
- Keep customer/NDA projects in separate private repositories; never solve access control by putting confidential content into the public MB library.

For a one-person freelance workflow, pull requests are optional, but keeping the required KiCad CI status gate on the default branch is still useful because it catches changes made from another workstation or with local hooks bypassed.

## Release governance

Do not create a public version tag until the license decision is complete and a root license file is committed. A valid `v*` tag runs the full KiCad 10 gate, builds packed user symbol libraries, emits `SHA256SUMS.txt`, and creates GitHub release notes automatically. Protect release tags from update/deletion so customer projects can safely pin either the tag or its commit.

For stronger supply-chain controls, GitHub also supports pinning third-party Actions by full commit SHA. This repository currently uses major-version pins plus Dependabot; review every automated Action update before merging.
