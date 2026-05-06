# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] — 2026-04-01

### Added
- Initial public release of `agentic-core` and `@agentic-core/engine`
- TypeScript package with `AgentBrain`, `ToolRegistry`, `PolicyEngine`, `SessionLane`, `ChannelRouter`, `PrivacyRouter`
- Python package with `BaseSpecialistAgent`, `ThresholdService`, `SkillEngine`, `BaseWorkflow`, `run_cross_examination`
- Built-in Anthropic and OpenAI adapters for both TypeScript and Python
- Redis-backed `TelemetryStore` implementation for Python
- Three TypeScript examples: simple-agent, policy-gated-agent, multichannel-agent
- Three Python examples: simple-audit, threshold-demo, durable-workflow

<!--
Template:

## [0.2.0] — YYYY-MM-DD

### Added
- New feature description

### Changed
- Description of what changed

### Fixed
- Bug fix description

### Breaking
- Description of breaking change
-->
