"""Compose the pinned upstream Ray hook with local numeric metric capture."""
import os


def setup_worker():
    # Preserve the original loss registration; observation never replaces it.
    from agentlightning.verl.per_rollout_loss import register_in_worker
    register_in_worker()
    directory = os.environ.get('HOW_AGENTIC_METRICS_DIR')
    if directory:
        from capture_wandb import install_capture
        install_capture(directory)
    optimizer_directory=os.environ.get('HOW_AGENTIC_FULL_OPTIMIZER_DIR')
    if optimizer_directory:
        from full_optimizer_observer import install
        install(optimizer_directory)
