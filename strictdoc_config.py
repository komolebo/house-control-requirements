from strictdoc.core.project_config import ProjectConfig


def create_config() -> ProjectConfig:
    return ProjectConfig(
        project_title="House Control Requirements",
        # Read only this folder, so that a Python environment
        # inside the repository (such as myenv) is ignored.
        include_doc_paths=["/requirements/**"],
        project_features=[
            # On by default.
            "TABLE_SCREEN",
            "TRACEABILITY_SCREEN",
            "DEEP_TRACEABILITY_SCREEN",
            "SEARCH",
            # PDF export. Needs Google Chrome.
            "HTML2PDF",
        ],
    )
