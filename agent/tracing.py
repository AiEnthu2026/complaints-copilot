import mlflow


def enable(experiment: str = "/Shared/complaints-copilot") -> None:
    mlflow.set_tracking_uri("databricks")
    mlflow.set_experiment(experiment)
    mlflow.langchain.autolog()