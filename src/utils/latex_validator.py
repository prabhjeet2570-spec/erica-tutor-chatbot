"""
LaTeX validation and fixing utilities for ensuring proper rendering in Chainlit.
"""

import re
from typing import Tuple, List


class LaTeXValidator:
    """Validates and fixes common LaTeX formatting issues."""
    
    def __init__(self):
        # Patterns for detecting various LaTeX issues
        self.block_equation_pattern = re.compile(r'\$\$([^\$]+)\$\$', re.DOTALL)
        self.inline_equation_pattern = re.compile(r'(?<!\$)\$(?!\$)([^\$]+?)(?<!\$)\$(?!\$)')
        
    def validate_and_fix(self, text: str) -> Tuple[str, List[str]]:
        """
        Validate and fix LaTeX formatting issues in text.
        
        Args:
            text: The text containing LaTeX equations
            
        Returns:
            Tuple of (fixed_text, list_of_issues_found)
        """
        issues = []
        fixed_text = text
        
        # Fix 1: Replace \[ \] with $$ $$
        if r'\[' in fixed_text or r'\]' in fixed_text:
            issues.append("Replaced \\[ \\] with $$ $$")
            fixed_text = re.sub(r'\\\[', '$$', fixed_text)
            fixed_text = re.sub(r'\\\]', '$$', fixed_text)
        
        # Fix 2: Replace \( \) with $ $
        if r'\(' in fixed_text or r'\)' in fixed_text:
            issues.append("Replaced \\( \\) with $ $")
            fixed_text = re.sub(r'\\\(', '$', fixed_text)
            fixed_text = re.sub(r'\\\)', '$', fixed_text)
        
        # Fix 3: Fix incomplete aligned environments
        fixed_text, aligned_issues = self._fix_aligned_environments(fixed_text)
        issues.extend(aligned_issues)
        
        # Fix 4: Ensure proper escaping of backslashes in aligned environments
        fixed_text, escape_issues = self._fix_backslash_escaping(fixed_text)
        issues.extend(escape_issues)
        
        # Fix 5: Fix common equation environment issues
        fixed_text, eq_issues = self._fix_equation_environments(fixed_text)
        issues.extend(eq_issues)
        
        return fixed_text, issues
    
    def _fix_aligned_environments(self, text: str) -> Tuple[str, List[str]]:
        """Fix incomplete or malformed aligned environments."""
        issues = []
        
        # Pattern: Find $$ blocks that contain &= or \\ but are missing \begin{aligned}
        def fix_block(match):
            content = match.group(1).strip()
            
            # Check if it looks like multi-line equations (has &= or \\)
            has_alignment = '&=' in content or '&' in content
            has_linebreak = r'\\' in content
            
            # Check if it already has aligned environment
            has_begin_aligned = r'\begin{aligned}' in content
            has_end_aligned = r'\end{aligned}' in content
            
            if (has_alignment or has_linebreak):
                # Missing opening tag
                if not has_begin_aligned and not has_end_aligned:
                    issues.append("Added missing \\begin{aligned} and \\end{aligned}")
                    return f"$$\n\\begin{{aligned}}\n{content}\n\\end{{aligned}}\n$$"
                
                # Missing opening tag only
                elif not has_begin_aligned and has_end_aligned:
                    issues.append("Added missing \\begin{aligned}")
                    # Insert \begin{aligned} before the content
                    content = content.replace(r'\end{aligned}', '').strip()
                    return f"$$\n\\begin{{aligned}}\n{content}\n\\end{{aligned}}\n$$"
                
                # Missing closing tag only  
                elif has_begin_aligned and not has_end_aligned:
                    issues.append("Added missing \\end{aligned}")
                    return f"$$\n{content}\n\\end{{aligned}}\n$$"
            
            # No issues or fixes needed
            return match.group(0)
        
        fixed = self.block_equation_pattern.sub(fix_block, text)
        return fixed, issues
    
    def _fix_backslash_escaping(self, text: str) -> Tuple[str, List[str]]:
        """Ensure proper backslash escaping in aligned environments."""
        issues = []
        
        # Within $$ blocks containing aligned, ensure \\ for line breaks
        def fix_escaping(match):
            content = match.group(1)
            
            if r'\begin{aligned}' in content:
                # Count single backslashes that aren't part of commands
                # This is tricky - we want \\ for line breaks, but not to break \mathbf, \Delta, etc.
                
                # Look for single \ followed by a space or newline (likely meant to be \\)
                if re.search(r'\\(?=\s|$)', content):
                    issues.append("Fixed single backslash line breaks to double backslashes")
                    # Replace single \ at end of line with \\
                    content = re.sub(r'\\(\s+)', r'\\\\\1', content)
            
            return f"$${content}$$"
        
        fixed = self.block_equation_pattern.sub(fix_escaping, text)
        return fixed, issues
    
    def _fix_equation_environments(self, text: str) -> Tuple[str, List[str]]:
        """Fix common equation environment issues."""
        issues = []
        fixed = text
        
        # Replace equation/align environments with $$ $$ (Chainlit prefers $$)
        if r'\begin{equation}' in fixed:
            issues.append("Replaced \\begin{equation} with $$")
            fixed = re.sub(r'\\begin\{equation\}', '$$', fixed)
            fixed = re.sub(r'\\end\{equation\}', '$$', fixed)
        
        if r'\begin{align}' in fixed and r'\begin{aligned}' not in fixed:
            issues.append("Replaced \\begin{align} with \\begin{aligned}")
            fixed = re.sub(r'\\begin\{align\}', r'\\begin{aligned}', fixed)
            fixed = re.sub(r'\\end\{align\}', r'\\end{aligned}', fixed)
        
        return fixed, issues
    
    def validate_inline_math(self, text: str) -> List[str]:
        """Check for common inline math issues."""
        issues = []
        
        # Find all inline math
        inline_matches = self.inline_equation_pattern.findall(text)
        
        for match in inline_matches:
            # Check for unescaped special characters
            if '{' in match and '}' not in match:
                issues.append(f"Unmatched braces in inline math: ${match}$")
            
            if '_' in match and '{' not in match:
                issues.append(f"Unbraced subscript in: ${match}$")
        
        return issues
    
    def get_latex_examples(self) -> str:
        """Return examples of proper LaTeX formatting."""
        return """
PROPER LATEX FORMATTING EXAMPLES:

✓ CORRECT Inline math:
  The variable $x_k$ represents the state at time $k$.
  
✗ INCORRECT Inline math:
  The variable \\(x_k\\) represents the state at time \\(k\\).

✓ CORRECT Block equation (single line):
  $$f(x) = ax^2 + bx + c$$

✓ CORRECT Multi-line aligned equations:
  $$
  \\begin{aligned}
  x_{k+1} &= F(x_k) + G(x_k)u_k \\\\
  y_k &= H(x_k) + v_k
  \\end{aligned}
  $$

✗ INCORRECT Multi-line (missing \\begin{aligned}):
  $$
  x_{k+1} &= F(x_k) + G(x_k)u_k \\\\
  y_k &= H(x_k) + v_k
  $$

✗ INCORRECT (using \\[ \\]):
  \\[f(x) = ax^2 + bx + c\\]
"""


# Global validator instance
_validator = LaTeXValidator()


def validate_and_fix_latex(text: str, verbose: bool = False) -> str:
    """
    Convenience function to validate and fix LaTeX in text.
    
    Args:
        text: Text containing LaTeX
        verbose: If True, print issues found
        
    Returns:
        Fixed text
    """
    fixed_text, issues = _validator.validate_and_fix(text)
    
    if verbose and issues:
        print(f"\n⚠️  LaTeX issues found and fixed:")
        for issue in issues:
            print(f"  - {issue}")
    
    return fixed_text


def get_latex_formatting_guide() -> str:
    """Get the LaTeX formatting guide."""
    return _validator.get_latex_examples()
