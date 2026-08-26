"""Code quality analyzer."""

import re


class CodeQualityAnalyzer:
    """Analyze code quality metrics."""

    def analyze(self, files: list[dict]) -> dict:
        """Analyze code quality of PR files."""
        total_complexity = 0
        total_code_smells = 0
        total_potential_bugs = 0
        issues = []

        for file in files:
            if not file.get("patch"):
                continue

            analysis = self._analyze_file(file["filename"], file["patch"])
            total_complexity += analysis["complexity"]
            total_code_smells += analysis["code_smells"]
            total_potential_bugs += analysis["potential_bugs"]
            issues.extend(analysis["issues"])

        # Average complexity (0-10 scale)
        avg_complexity = min(10, round(total_complexity / max(len(files), 1)))

        # Calculate score
        score = 100
        score -= avg_complexity * 2
        score -= total_code_smells * 3
        score -= total_potential_bugs * 5
        score -= len(issues) * 2
        score = max(0, min(100, score))

        return {
            "complexity": avg_complexity,
            "code_smells": total_code_smells,
            "potential_bugs": total_potential_bugs,
            "issues": issues,
            "score": score,
        }

    def _analyze_file(self, filename: str, patch: str) -> dict:
        """Analyze a single file."""
        complexity = 0
        code_smells = 0
        potential_bugs = 0
        issues = []

        lines = [
            line for line in patch.split("\n")
            if line.startswith("+") and not line.startswith("+++")
        ]

        for line in lines:
            content = line[1:]  # Remove '+' prefix

            # Check for complexity indicators
            if re.search(r"\b(if|else|for|while|switch|case|catch|try)\b", content):
                complexity += 1

            # Check for code smells
            if re.search(r"function\s+\w+\s*\([^)]*\)\s*\{[^}]{100,}", content):
                code_smells += 1
                issues.append(f"{filename}: Long function detected")

            if re.search(r"\b(var)\b", content):
                code_smells += 1
                issues.append(f"{filename}: Use of 'var' instead of 'let' or 'const'")

            if re.search(r"console\.(log|debug|info)\(", content):
                code_smells += 1
                issues.append(f"{filename}: Console statement left in code")

            # Check for potential bugs
            if re.search(r"==(?!=)", content) and not re.search(r"===", content):
                potential_bugs += 1
                issues.append(f"{filename}: Loose equality (==) used instead of strict (===)")

            if re.search(r"\bnull\b", content) and re.search(r"\.", content):
                potential_bugs += 1
                issues.append(f"{filename}: Potential null reference")

            if re.search(r"eval\s*\(", content):
                potential_bugs += 1
                issues.append(f"{filename}: Use of eval() detected")

        return {
            "complexity": complexity,
            "code_smells": code_smells,
            "potential_bugs": potential_bugs,
            "issues": issues,
        }
