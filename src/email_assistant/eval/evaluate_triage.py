# src/email_assistant/eval/evaluate_triage.py
"""Email triage evaluation runner

Summary:
- This script wires up a small evaluation pipeline that runs the
    StateGraph-based `email_assistant` on a curated dataset of example
    emails (`examples_triage`) and computes a simple classification
    accuracy measure. It stores results in LangSmith and creates a
    small bar-plot visualization of performance.

Visual workflow (Mermaid-like):

```mermaid
flowchart TB
    A[Dataset: examples_triage] --> B[LangSmith Dataset]
    B --> C[Run `target_email_assistant` on each example]
    C --> D[Collect assistant outputs]
    D --> E[Run `classification_evaluator`]
    E --> F[Aggregate scores & save visualization]
```

Beginner notes:
- `langsmith.Client` stores datasets, examples, and experiment results.
- `target_email_assistant` wraps calling the workflow agent and
    returns a lightweight dict with the `classification_decision` key.
"""

from langsmith import Client
from langsmith import testing as t

import os
import matplotlib.pyplot as plt
from datetime import datetime

from email_assistant.eval.email_dataset import examples_triage

from email_assistant.email_assistant import email_assistant

# Create a LangSmith client used to store datasets and experiment results
client = Client()

# Name used inside LangSmith to identify this dataset
dataset_name = "Interrupt Workshop: E-mail Triage Dataset"

# Ensure the dataset exists in LangSmith; create and populate it if missing
if not client.has_dataset(dataset_name=dataset_name):

    # Create a new dataset object (stored remotely in LangSmith)
    dataset = client.create_dataset(
        dataset_name=dataset_name,
        description="A dataset of e-mails and their triage decisions."
    )

    # Upload example items (from `examples_triage`) into the dataset
    client.create_examples(dataset_id=dataset.id, examples=examples_triage)

# Target functions that run our email assistants
def target_email_assistant(inputs: dict) -> dict:
    """Run the StateGraph workflow agent on a single dataset example.

    This function is the adapter used by LangSmith's evaluation runner.
    It receives a dataset row (a dict) with the field `email_input` and
    calls `email_assistant.invoke(...)` which runs the workflow defined
    in `email_assistant.py`.

    Args:
        inputs: A dataset row containing at least the `email_input` field.

    Returns:
        A dict containing `classification_decision` so the evaluator can
        compare it against the ground-truth label.
    """
    try:
        # Invoke the workflow-based assistant with the email text
        response = email_assistant.invoke({"email_input": inputs["email_input"]})

        # The workflow is expected to return a `classification_decision` key.
        # If the workflow changes shape, we defend by returning 'unknown'.
        if "classification_decision" in response:
            return {"classification_decision": response['classification_decision']}
        else:
            print("No classification_decision in response from workflow agent")
            return {"classification_decision": "unknown"}
    except Exception as e:
        # Catch and log any unexpected errors during agent invocation.
        print(f"Error in workflow agent: {e}")
        return {"classification_decision": "unknown"}

## Evaluator
# The key used in LangSmith feedback records for the classifier label
feedback_key = "classification"


def classification_evaluator(outputs: dict, reference_outputs: dict) -> bool:
    """Simple evaluator that returns True if the predicted classification
    exactly matches the reference (case-insensitive).

    This is intentionally strict: it enforces exact label equality. For
    more forgiving evaluation, you could implement fuzzy matching or a
    mapping between equivalent labels.
    """
    return outputs["classification_decision"].lower() == reference_outputs["classification"].lower()


# Run the evaluation over the dataset in LangSmith. `client.evaluate` will
# iterate over examples, call `target_email_assistant` for each, and run the
# provided evaluators. Results are returned as an ExperimentResults object.
experiment_results_workflow = client.evaluate(
    target_email_assistant,  # function that runs the assistant on one example
    data=dataset_name,  # the LangSmith dataset to evaluate against
    evaluators=[classification_evaluator],  # list of evaluator callables
    experiment_prefix="E-mail assistant workflow",
    max_concurrency=2,  # control parallelism during evaluation
)

## Add visualization
# Convert evaluation results to pandas DataFrame for analysis/visualization
df_workflow = experiment_results_workflow.to_pandas()

# The evaluation framework stores feedback under a column named
# 'feedback.classification_evaluator' when the evaluator is used. We
# compute the mean score (0-1) as a simple aggregate metric.
workflow_score = (
    df_workflow[f'feedback.classification_evaluator'].mean()
    if f'feedback.classification_evaluator' in df_workflow.columns
    else 0.0
)

# Visualization: a simple bar chart showing average score for the agent
plt.figure(figsize=(10, 6))
models = ['Agentic Workflow']
scores = [workflow_score]

# Draw bars (single bar here, but expandable to multiple models)
plt.bar(models, scores, color=['#5DA5DA'], width=0.5)

# Add labels and a descriptive title
plt.xlabel('Agent Type')
plt.ylabel('Average Score')
plt.title(f'Email Triage Performance Comparison - {feedback_key.capitalize()} Score')

# Annotate the bar with the numeric score
for i, score in enumerate(scores):
    plt.text(i, score + 0.02, f'{score:.2f}', ha='center', fontweight='bold')

# Constrain y-axis and add grid lines for readability
plt.ylim(0, 1.1)
plt.grid(axis='y', linestyle='--', alpha=0.7)

# Ensure the results folder exists and save the plot with a timestamp
os.makedirs('eval/results', exist_ok=True)
timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
plot_path = f'eval/results/triage_comparison_{timestamp}.png'
plt.savefig(plot_path)
plt.close()

print(f"\nEvaluation visualization saved to: {plot_path}")
print(f"Agent With Router Score: {workflow_score:.2f}")

