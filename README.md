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

You need Python 3.10 or newer.

```
pip install strictdoc
strictdoc server .
```

Then open http://127.0.0.1:5111. Press Ctrl+C to stop.
