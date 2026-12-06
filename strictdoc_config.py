from strictdoc.core.project_config import ProjectConfig


def create_config() -> ProjectConfig:
    return ProjectConfig(
        project_title="House Control Requirements",
        # Read only this folder, so that a Python environment
        # inside the repository (such as myenv) is ignored.
        include_doc_paths=["/requirements/**"],
    )
