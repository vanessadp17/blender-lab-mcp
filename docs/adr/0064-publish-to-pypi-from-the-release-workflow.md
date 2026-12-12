# 0064. Publish to PyPI from the release workflow

- Status: Accepted
- Date: 2026-12-12
- Implemented: No
- Commits: none

## Context

A release only made a tag and a GitHub release (0009). People should be able to install syren with one command. An upload to PyPI is permanent, and the tests ran from the checkout, so a file missing from the package would go unnoticed.

## Decision

`_package.yml` builds the package, installs it outside the checkout, runs the unit tests against it and runs its command. It is called on every change and again on release, and it uses the newest versions of our dependencies, as a user's install does.

`release.yml` uploads the files that passed this check to PyPI after the GitHub release is made. It signs in with trusted publishing: PyPI accepts uploads from this repository, this workflow file and the `pypi` environment, so there is no token to store or leak. Only the upload job can sign in, and it does not check out or build anything. The environment asks one of the two authors to approve each upload.

The first upload does not wait for the add-on in the package (0052), because it is what claims the name. Until then the README links to the add-on.

## Consequences

A release needs one more click. Renaming the repository, `release.yml` or the environment means changing the publisher on PyPI first. A bad version can be withdrawn but not replaced, so it needs a new patch release. A new version of a dependency that breaks syren fails our CI too, which is how we find out before users do. The approval rule is set in the GitHub web interface, not in the repository.
