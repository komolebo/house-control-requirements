# house-control-requirements

Smart home requirements, managed with [StrictDoc](https://strictdoc.readthedocs.io/).
All requirements are placeholders for now.

Each requirement's STATUS is one of Draft, Proposed, Rejected, Approved or
Deprecated. `requirements/0_about/about.sdoc` says what each one means, and
the `requirements.sgra` grammar in each folder makes the build fail on any
other value. The three `requirements.sgra` files must stay identical:
StrictDoc only imports a grammar from the document's own folder.

| Level | File | Code repository |
|---|---|---|
| About | `requirements/0_about/about.sdoc` | - |
| Customer | `requirements/1_customer/customer.sdoc` | - |
| System | `requirements/2_system/system.sdoc` | - |
| Technical | `requirements/3_technical/core.sdoc` | house-control-core |
| Technical | `requirements/3_technical/front.sdoc` | house-control-front |
| Technical | `requirements/3_technical/bridge.sdoc` | house-control-bridge |
| Technical | `requirements/3_technical/devices.sdoc` | house-control-devices |
| Technical | `requirements/3_technical/cloud.sdoc` | house-control-cloud |
| Technical | `requirements/3_technical/webapp.sdoc` | house-control-cloud |
| Technical | `requirements/3_technical/proto.sdoc` | house-control-proto |
| Component tests | `requirements/4_tests/component_*.sdoc`, one per part | the part's repository |
| Integration tests | `requirements/4_tests/integration.sdoc` | the part's repository, house-control-system |
| System tests | `requirements/4_tests/system.sdoc` | house-control-system |
| Acceptance tests | `requirements/4_tests/acceptance.sdoc` | house-control-system |
| Verification | `requirements/4_tests/verification.sdoc` | - |

## View on your PC

You need Python 3.10 or newer. The commands are for Git Bash on Windows, and
assume that the repository is in your home folder (`~`): change the `cd` path
if it is somewhere else. To only generate a report, see
[Generate a report](#generate-a-report).
`requirements.txt` lists the Python packages to install (StrictDoc). It does not
contain the smart home requirements: those are in the `requirements/` folder.

First time only:

```
py -m venv ~/strictdoc-env
source ~/strictdoc-env/Scripts/activate
cd ~/house-control-requirements
python -m pip install -r requirements.txt
```

Every time:

```
source ~/strictdoc-env/Scripts/activate
cd ~/house-control-requirements
strictdoc server .
```

Then open http://127.0.0.1:5111. Press Ctrl+C to stop.

## Generate a report

`report.sh` exports the requirements in one step. It finds the Python
environment by itself (`myenv/`, `.venv/` or `~/strictdoc-env/`), and creates
`.venv/` with StrictDoc if there is none. Run it in Git Bash from the
repository folder:

```
./report.sh                    # HTML report, start at output/html/index.html
./report.sh --format pdf       # PDF per document, in output/html2pdf/pdf (needs Google Chrome)
./report.sh --format excel     # .xlsx per document, in output/excel
./report.sh --format pdf --open
./report.sh --format coverage --open   # test coverage page, in output/coverage
```

The coverage page shows how many requirements are fully covered by tests, now
and over time. Each run saves the numbers of the day in
`docs/coverage-history.csv` (a later run on the same day replaces them), so
commit that file. `requirements/0_about/about.sdoc`, section "Test coverage",
says when a requirement counts as covered.

Other formats: `json`, `reqif`, `rst`. `--output DIR` writes somewhere other
than `output/`. `./report.sh --help` lists all options.
