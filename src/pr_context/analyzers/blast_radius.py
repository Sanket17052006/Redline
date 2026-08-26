"""Blast radius analyzer."""

import re


class BlastRadiusAnalyzer:
    """Analyze blast radius of PR changes."""

    def analyze(self, files: list[dict]) -> dict:
        """Analyze blast radius of PR files."""
        affected_files = set()
        direct_dependencies = set()
        transitive_dependencies = set()
        packages = set()

        for file in files:
            if not file.get("patch"):
                continue

            analysis = self._analyze_file_impact(file["filename"], file["patch"])
            affected_files.update(analysis["affected_files"])
            direct_dependencies.update(analysis["direct_dependencies"])
            transitive_dependencies.update(analysis["transitive_dependencies"])
            packages.update(analysis["packages"])

        return {
            "affected_files": len(affected_files),
            "direct_dependencies": len(direct_dependencies),
            "transitive_dependencies": len(transitive_dependencies),
            "packages": list(packages)[:10],  # Top 10 packages
        }

    def _analyze_file_impact(self, filename: str, patch: str) -> dict:
        """Analyze impact of a single file."""
        affected_files = set()
        direct_dependencies = set()
        transitive_dependencies = set()
        packages = set()

        lines = [
            line for line in patch.split("\n")
            if line.startswith("+") and not line.startswith("+++")
        ]

        for line in lines:
            content = line[1:]  # Remove '+' prefix

            # Check for imports/requires
            import_matches = re.findall(r'(?:import|from|require)\s+[\'"]([^\'"]+)[\'"]', content)
            for module in import_matches:
                if module.startswith("."):
                    # Relative import
                    affected_files.add(self._resolve_path(filename, module))
                else:
                    # External package
                    if module.startswith("@"):
                        package_name = "/".join(module.split("/")[:2])
                    else:
                        package_name = module.split("/")[0]
                    packages.add(package_name)
                    direct_dependencies.add(module)

            # Check for function calls that might indicate dependencies
            function_calls = re.findall(r"\b\w+\.\w+\s*\(", content)
            for call in function_calls:
                object_match = re.match(r"^(\w+)\.", call)
                if object_match:
                    transitive_dependencies.add(object_match.group(1))

        return {
            "affected_files": list(affected_files),
            "direct_dependencies": list(direct_dependencies),
            "transitive_dependencies": list(transitive_dependencies),
            "packages": list(packages),
        }

    def _resolve_path(self, current_file: str, relative_path: str) -> str:
        """Resolve relative path."""
        current_dir = "/".join(current_file.split("/")[:-1])
        parts = current_dir.split("/") + relative_path.split("/")

        resolved: list[str] = []
        for part in parts:
            if part == "..":
                if resolved:
                    resolved.pop()
            elif part != ".":
                resolved.append(part)

        return "/".join(resolved)
