# Contributing

Guidelines for contributing to this project.

## Getting Started

### Development Setup

1. **Fork and clone the repository**
   ```bash
   git clone https://github.com/YOUR_USERNAME/portfolio-cli-tracker.git
   cd portfolio-cli-tracker
   ```

2. **Create a virtual environment**
   ```bash
   python3 -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Create a feature branch**
   ```bash
   git checkout -b feature/your-feature-name
   ```

## Development Guidelines

### Code Style

- **Python**: Follow [PEP 8](https://pep8.org/) style guide
- **Line length**: Max 120 characters
- **Docstrings**: Use Google-style docstrings
- **Type hints**: Use type hints where applicable

### Code Organization

- Keep functions focused and single-purpose
- Use meaningful variable and function names
- Add comments for complex logic
- Group related functionality together

### Example Code Style

```python
def calculate_asset_value(price: float, quantity: int, multiplier: int = 1) -> float:
    """Calculate the total value of an asset.
    
    Args:
        price: Current price per unit
        quantity: Number of units owned
        multiplier: Multiplier for options (default: 1)
    
    Returns:
        Total value of the asset
    """
    return price * quantity * multiplier
```

## Testing

Before submitting a PR:

1. **Test the application**
   ```bash
   python cli_tracker.py
   ```

2. **Test key features**
   - [ ] Application starts without errors
   - [ ] Price updates work
   - [ ] All keyboard controls function
   - [ ] Sorting works correctly
   - [ ] Data provider switching works
   - [ ] Application exits cleanly

3. **Test edge cases**
   - Empty portfolio
   - Network errors
   - Invalid API keys
   - Rate limiting

## Commit Messages

Use clear, descriptive commit messages:

### Format
```
<type>: <subject>

<body>
```

### Types
- `feat`: New feature
- `fix`: Bug fix
- `docs`: Documentation changes
- `style`: Code style changes (formatting, etc.)
- `refactor`: Code refactoring
- `perf`: Performance improvements
- `test`: Adding tests
- `chore`: Maintenance tasks

### Examples
```
feat: Add support for cryptocurrency tracking

- Integrate CoinGecko API
- Add crypto symbol detection
- Update display formatting for crypto prices
```

```
fix: Prevent crash when API key is invalid

- Add proper error handling for auth failures
- Display user-friendly error message
- Allow retry without restarting app
```

## Pull Request Process

1. **Update documentation**
   - Update README.md if adding features
   - Add docstrings to new functions
   - Update CHANGELOG if present

2. **Test thoroughly**
   - Test on your platform
   - Verify no regressions

3. **Create the PR**
   - Use a clear title
   - Describe what changed and why
   - Reference any related issues
   - Add screenshots if UI changed

4. **PR Template**
   ```markdown
   ## Description
   Brief description of changes
   
   ## Type of Change
   - [ ] Bug fix
   - [ ] New feature
   - [ ] Breaking change
   - [ ] Documentation update
   
   ## Testing
   - [ ] Tested locally
   - [ ] All controls work
   - [ ] No errors in console
   
   ## Screenshots (if applicable)
   Add screenshots here
   ```

## Reporting Bugs

### Before Reporting
- Check existing issues
- Verify it's reproducible
- Test with latest version

### Bug Report Template
```markdown
**Describe the bug**
Clear description of the bug

**To Reproduce**
Steps to reproduce:
1. Go to '...'
2. Click on '...'
3. See error

**Expected behavior**
What should happen

**Screenshots**
If applicable

**Environment:**
- OS: [e.g. Ubuntu 22.04]
- Python version: [e.g. 3.10.0]
- Terminal: [e.g. GNOME Terminal]

**Additional context**
Any other relevant information
```

## Feature Requests

Feature requests:

1. Check if it's already requested
2. Describe the feature clearly
3. Explain the use case
4. Consider implementation complexity

### Feature Request Template
```markdown
**Feature Description**
Clear description of the feature

**Use Case**
Why is this feature needed?

**Proposed Solution**
How should it work?

**Alternatives Considered**
Other approaches you've thought about
```

## Areas for Contribution

Areas that need help:

### High Priority
- [ ] Add unit tests
- [ ] Support for more brokers (Robinhood, Fidelity)
- [ ] Configuration file support
- [ ] Export functionality (CSV, JSON)

### Medium Priority
- [ ] Historical price charts
- [ ] Price alerts
- [ ] Multiple portfolio support
- [ ] Desktop notifications

### Nice to Have
- [ ] Themes/color schemes
- [ ] Custom column layouts
- [ ] Watchlist feature
- [ ] Performance analytics

## Resources

- [Python Style Guide (PEP 8)](https://pep8.org/)
- [Rich Documentation](https://rich.readthedocs.io/)
- [yfinance Documentation](https://github.com/ranaroussi/yfinance)
- [Public.com API Docs](https://public.com/api-docs)

## Code of Conduct

Don't be an asshole. Don't waste people's time.

## Questions

- Open a [GitHub Discussion](https://github.com/YOUR_USERNAME/portfolio-cli-tracker/discussions)
- Check existing issues and PRs
- Read the documentation

## License

By contributing, you agree that your contributions will be licensed under the MIT License.

---
