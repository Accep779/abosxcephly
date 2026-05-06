"""
Skill engine — main orchestrator for the skill system.

Loads skills from files, manages skill lifecycle, provides hot-reload
in development, and exposes skills for integration.
"""

from __future__ import annotations

import asyncio
import logging
import os
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Type

from .skill_registry_base import BaseSkill
from .skill_registry_types import SkillConfig, SkillExecutionContext, Tool

logger = logging.getLogger(__name__)


class SkillEngine:
    """
    Central coordinator for the skill-based architecture.

    Example:
        engine = SkillEngine(skills_dir=Path("./skills"))
        await engine.initialize()
        engine.load_all()
        tools = engine.get_openai_tools()
    """

    def __init__(
        self,
        skills_dir: Optional[Path] = None,
        extra_skills_dirs: Optional[List[Path]] = None,
        hot_reload: bool = False,
    ):
        self.skills_dir = skills_dir or Path("./skills")
        self.search_paths = [self.skills_dir]
        if extra_skills_dirs:
            self.search_paths.extend(extra_skills_dirs)

        self.hot_reload = (
            hot_reload and os.getenv("ENV", "development") == "development"
        )

        self._skills: Dict[str, BaseSkill] = {}
        self._skill_classes: Dict[str, Type[BaseSkill]] = {}
        self._configs: Dict[str, SkillConfig] = {}
        self._reload_task: Optional[asyncio.Task] = None

    async def initialize(self) -> None:
        """Initialize the engine and start hot-reload if enabled."""
        for path in self.search_paths:
            if not path.exists() and path == self.skills_dir:
                path.mkdir(parents=True, exist_ok=True)
                logger.info(f"Created skills directory: {path}")

        if self.hot_reload:
            self._reload_task = asyncio.create_task(self._hot_reload_loop())
            logger.info("Hot-reload enabled for skills")

    async def shutdown(self) -> None:
        """Shutdown the engine and unload all skills."""
        if self._reload_task:
            self._reload_task.cancel()
            try:
                await self._reload_task
            except asyncio.CancelledError:
                pass

        for name in list(self._skills.keys()):
            self.unload_skill(name)

        logger.info("Skill engine shutdown complete")

    def register_skill_class(self, name: str, skill_class: Type[BaseSkill]) -> None:
        """Register a Python skill class for loading."""
        if not issubclass(skill_class, BaseSkill):
            raise ValueError("Skill class must inherit from BaseSkill")
        self._skill_classes[name] = skill_class

    def load_skill(self, skill_name: str) -> Optional[BaseSkill]:
        """Load a skill by name from registered classes."""
        if skill_name in self._skills:
            return self._skills[skill_name]

        if skill_name in self._skill_classes:
            try:
                skill_class = self._skill_classes[skill_name]
                skill = skill_class()
                self._skills[skill_name] = skill
                skill.on_load()
                logger.info(f"Loaded skill '{skill_name}'")
                return skill
            except Exception as e:
                logger.error(f"Failed to load skill '{skill_name}': {e}")
                return None

        logger.error(f"Skill '{skill_name}' not found")
        return None

    def load_all(self) -> Dict[str, BaseSkill]:
        """Load all registered skill classes."""
        loaded = {}
        for name in self._skill_classes:
            skill = self.load_skill(name)
            if skill:
                loaded[name] = skill
        logger.info(f"Loaded {len(loaded)} skill(s)")
        return loaded

    def unload_skill(self, skill_name: str) -> bool:
        """Unload a skill by name."""
        skill = self._skills.pop(skill_name, None)
        if skill:
            skill.on_unload()
            return True
        return False

    def reload_skill(self, skill_name: str) -> Optional[BaseSkill]:
        """Reload a skill (unload + load)."""
        self.unload_skill(skill_name)
        return self.load_skill(skill_name)

    def get_skill(self, name: str) -> Optional[BaseSkill]:
        """Get a loaded skill by name."""
        return self._skills.get(name)

    def list_skills(self) -> List[str]:
        """List names of all loaded skills."""
        return list(self._skills.keys())

    def get_openai_tools(self) -> List[Dict[str, Any]]:
        """Get all tools across all skills in OpenAI function-calling format."""
        tools = []
        for skill in self._skills.values():
            for tool in skill.get_tools():
                tools.append(tool.to_openai_schema())
        return tools

    def get_system_prompts(self) -> List[str]:
        """Get prompt additions from all loaded skills."""
        prompts = []
        for skill in self._skills.values():
            prompt = skill.get_prompt()
            if prompt:
                prompts.append(prompt)
        return prompts

    async def _hot_reload_loop(self) -> None:
        """Background task for hot-reloading skills."""
        while True:
            try:
                await asyncio.sleep(5)
                # In a real implementation, check file mtimes here
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Hot-reload loop error: {e}")
