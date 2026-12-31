# Optional Unity desktop adapter

Confirm the exact version from ProjectSettings/ProjectVersion.txt. Keep the engine, renderer, package set, IDs, asset metadata, scene references and save data stable. Get approval for upgrades. Prefer editor tooling for scene, prefab and asset changes. Avoid editing generated caches. Keep editor-only code and debug features out of release players.

Use Tools/workflow.py to acquire the writer lock first. Close this project in Unity. Use Tools/unity.py for an isolated run. It reads the installed Unity Hub editor version or a configured executable and copies Assets, Packages and ProjectSettings to a new disposable directory. Review custom editor startup code before running an unfamiliar project. Linked trees, local package references outside the copy and custom build pipelines require adaptation. Budget free disk for a full import.

Run EditMode and PlayMode separately. Use --filter only for focused tests. Preserve XML and logs, and verify the platform and filter before reusing evidence. Builds target the host desktop (Windows x64, Linux x64 or macOS) with enabled scenes from EditorBuildSettings. A helper is injected in the disposable copy only. Distinguish development and player builds. Verify debug separation, launch, input and game feel independently.

For a project with an approved parallel runner, measure startup and case durations separately. Give the longest groups to separate copies first and account for extra editor launches. Verify the full case list against the original suite. The included adapter runs one isolated copy at a time.

For each desktop package, record the source commit, platform and build configuration. Verify the files for that target and check debug features separately in development and release players. Record the devices on which the package actually launched.
