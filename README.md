# house-control-requirements

Smart home requirements, managed with [StrictDoc](https://strictdoc.readthedocs.io/).
All requirements are placeholders for now.

| Level | File | Code repository |
|---|---|---|
| Customer | `requirements/1_customer.sdoc` | - |
| System | `requirements/2_system.sdoc` | - |
| Technical | `requirements/technical/core.sdoc` | house-control-core |
| Technical | `requirements/technical/front.sdoc` | house-control-front |
| Technical | `requirements/technical/hub.sdoc` | house-control-hub |
| Technical | `requirements/technical/devices.sdoc` | house-control-devices |
| Technical | `requirements/technical/cloud.sdoc` | house-control-cloud |
| Technical | `requirements/technical/proto.sdoc` | house-control-proto |

## View on your PC

You need Python 3.10 or newer. The commands are for Git Bash on Windows, and
assume that the repository is in your home folder (`~`).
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

## Export to PDF

You need Google Chrome. Run this in the repository folder:

```
strictdoc export . --formats=html2pdf
```

The PDF files are saved in `output/html2pdf/pdf`.
