"""Diagram generator for flow, structure, and HWW analysis."""

from rich.console import Console

console = Console()


class DiagramGenerator:
    """Generate various diagrams and analysis."""

    def generate_flow_diagram(self, results: dict) -> str:
        """Generate a flow diagram showing PR impact."""
        blast = results.get("blast_radius", {})
        affected = blast.get("affected_files", 0)
        deps = blast.get("direct_dependencies", 0)

        diagram = f"""
```mermaid
graph LR
    A[PR Changes] --> B[Direct Impact]
    A --> C[Transitive Impact]
    B --> D[{affected} Files]
    B --> E[{deps} Dependencies]
    C --> F[Downstream Services]
    C --> G[Other Repos]
    D --> H[Tests]
    E --> H
    F --> I[Integration Points]
    G --> I
```
"""
        return diagram

    def generate_structure_diagram(self, results: dict) -> str:
        """Generate a structure diagram showing code organization."""
        code = results.get("code_quality", {})
        complexity = code.get("complexity", 0)

        # Determine complexity level
        if complexity > 7:
            level = "HIGH"
        elif complexity > 4:
            level = "MEDIUM"
        else:
            level = "LOW"

        diagram = f"""
```mermaid
graph TD
    A[Code Structure] --> B[Complexity: {level}]
    A --> C[Code Smells: {code.get('code_smells', 0)}]
    A --> D[Potential Bugs: {code.get('potential_bugs', 0)}]
    B --> E[Functions]
    B --> F[Classes]
    B --> G[Modules]
    E --> H[Nested Logic]
    F --> I[Inheritance]
    G --> J[Imports]
```
"""
        return diagram

    def generate_hww_analysis(self, results: dict) -> str:
        """Generate How/What/Why analysis."""
        risk = results.get("risk_level", "low")
        quality = results.get("quality_score", 0)

        analysis = f"""
## How
This PR modifies code that affects {results.get('blast_radius', {}).get('affected_files', 0)} files
and has {results.get('blast_radius', {}).get('direct_dependencies', 0)} direct dependencies.
The changes have been analyzed for code quality, blast radius, and historical patterns.

## What
- **Risk Level**: {risk.upper()}
- **Quality Score**: {quality}/100
- **Files Changed**: {results.get('files_analyzed', 0)}
- **Change Frequency**: {results.get('historical', {}).get('change_frequency', 0)}x in 30 days

## Why
{'This PR has a high risk score due to:' if risk == 'high' else 'Key factors in this analysis:'}
- Code complexity: {results.get('code_quality', {}).get('complexity', 0)}/10
- Code smells: {results.get('code_quality', {}).get('code_smells', 0)}
- Potential bugs: {results.get('code_quality', {}).get('potential_bugs', 0)}
- Past bugs in affected files: {results.get('historical', {}).get('past_bugs', 0)}

### Recommendations
"""
        for rec in results.get("recommendations", []):
            analysis += f"- {rec}\n"

        return analysis
