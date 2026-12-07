# house-control-requirements

Smart home requirements, managed with [StrictDoc](https://strictdoc.readthedocs.io/).
All requirements are placeholders for now.

| Level | File | Code repository |
|---|---|---|
| Customer | `requirements/1_customer/customer.sdoc` | - |
| System | `requirements/2_system/system.sdoc` | - |
| Technical | `requirements/3_technical/core.sdoc` | house-control-core |
| Technical | `requirements/3_technical/front.sdoc` | house-control-front |
| Technical | `requirements/3_technical/hub.sdoc` | house-control-hub |
| Technical | `requirements/3_technical/devices.sdoc` | house-control-devices |
| Technical | `requirements/3_technical/cloud.sdoc` | house-control-cloud |
| Technical | `requirements/3_technical/proto.sdoc` | house-control-proto |

## View on your PC

You need Python 3.10 or newer. Run this in Git Bash from the repository folder:

```
./server.sh           # then open http://127.0.0.1:5111
./server.sh --open    # opens the browser for you
./server.sh -p 8080   # another port
```

Press Ctrl+C to stop. In the server you can also edit requirements in the
browser; the changes are saved to the `.sdoc` files.

The script finds the Python environment by itself (`myenv/`, `.venv/` or
`~/strictdoc-env/`), and creates `.venv/` with StrictDoc if there is none.
`requirements.txt` lists the Python packages it installs (StrictDoc). It does
not contain the smart home requirements: those are in the `requirements/` folder.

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
```

Other formats: `json`, `reqif`, `rst`. `--output DIR` writes somewhere other
than `output/`. `./report.sh --help` lists all options.
