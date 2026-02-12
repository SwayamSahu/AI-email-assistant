# src/email_assistant/configuration.py
"""Define the configurable parameters for the agent.

This module handles loading and managing configuration settings for the email assistant agent.
It provides a way to read configuration from either environment variables or runtime config objects.
"""

import os
from dataclasses import dataclass, fields
from typing import Any, Optional

from langchain_core.runnables import RunnableConfig


@dataclass(kw_only=True)
class Configuration:
    """
    Configuration class for managing agent settings.
    
    This is a dataclass that stores all configurable parameters needed by the email assistant.
    It allows settings to be loaded from:
    1. Environment variables (e.g., MODEL_NAME environment variable)
    2. Runtime configuration objects (RunnableConfig)
    
    Using @dataclass decorator automatically generates __init__, __repr__, and other methods.
    Using kw_only=True means all fields must be passed as keyword arguments.
    """

    @classmethod
    def from_runnable_config(
        cls, config: Optional[RunnableConfig] = None
    ) -> "Configuration":
        """
        Create a Configuration instance from a RunnableConfig object.
        
        This is a class method that acts as an alternative constructor. It attempts to load
        configuration from multiple sources in this order:
        1. From the config["configurable"] dictionary (runtime configuration passed to the agent)
        2. From environment variables (uppercase version of the field name)
        
        Args:
            config: Optional RunnableConfig object that may contain configuration settings
        
        Returns:
            A Configuration instance with all loaded settings
        """
        # Extract the configurable dictionary from the RunnableConfig object, or use empty dict if not present
        configurable = (
            config["configurable"] if config and "configurable" in config else {}
        )
        
        # Build a dictionary of configuration values by iterating through all dataclass fields
        # For each field, check: first check environment variable (uppercase), then check configurable dict
        values: dict[str, Any] = {
            f.name: os.environ.get(f.name.upper(), configurable.get(f.name))
            for f in fields(cls)  # fields() gets all dataclass fields
            if f.init  # Only process fields that are initialized (f.init=True)
        }

        # Create and return a Configuration instance, filtering out None values
        # This ensures we only set fields that actually have values
        return cls(**{k: v for k, v in values.items() if v})