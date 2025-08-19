# Contributing to Medical Q&A Chatbot

Thank you for your interest in contributing to the Medical Q&A Chatbot! We welcome all contributions, including bug reports, feature requests, documentation improvements, and code contributions.

## 📋 Table of Contents

- [Code of Conduct](#code-of-conduct)
- [How Can I Contribute?](#how-can-i-contribute)
  - [Reporting Bugs](#reporting-bugs)
  - [Suggesting Enhancements](#suggesting-enhancements)
  - [Your First Code Contribution](#your-first-code-contribution)
  - [Pull Requests](#pull-requests)
- [Development Setup](#development-setup)
- [Code Style](#code-style)
- [Testing](#testing)
- [Documentation](#documentation)
- [License](#license)

## Code of Conduct

This project and everyone participating in it is governed by our [Code of Conduct](CODE_OF_CONDUCT.md). By participating, you are expected to uphold this code.

## How Can I Contribute?

### Reporting Bugs

Bugs are tracked as [GitHub issues](https://guides.github.com/features/issues/). When creating a bug report, please include:

1. A clear, descriptive title
2. Steps to reproduce the issue
3. Expected vs. actual behavior
4. Screenshots if applicable
5. Your environment (OS, Python version, etc.)
6. Any relevant error messages

### Suggesting Enhancements

We welcome suggestions for new features or improvements. Please:

1. Check if a similar feature request already exists
2. Describe the feature/enhancement in detail
3. Explain why this would be valuable
4. Include any mockups or examples if applicable

### Your First Code Contribution

1. Fork the repository
2. Create a new branch for your feature/fix: `git checkout -b feature/amazing-feature`
3. Make your changes
4. Add tests if applicable
5. Ensure all tests pass
6. Submit a pull request

### Pull Requests

1. Keep PRs focused on a single feature/bugfix
2. Update documentation as needed
3. Include tests for new functionality
4. Ensure all tests pass
5. Follow the project's code style
6. Update the CHANGELOG.md with your changes

## Development Setup

1. Fork and clone the repository
2. Set up a virtual environment:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: .\venv\Scripts\activate
   ```
3. Install development dependencies:
   ```bash
   pip install -r requirements-dev.txt
   ```
4. Install pre-commit hooks:
   ```bash
   pre-commit install
   ```

## Code Style

- Follow [PEP 8](https://www.python.org/dev/peps/pep-0008/) style guide
- Use type hints for all function signatures
- Keep functions small and focused
- Write docstrings for all public functions/classes
- Use meaningful variable and function names

## Testing

Run the test suite with:
```bash
pytest
```

We aim for high test coverage. Please add tests for any new functionality.

## Documentation

- Update documentation when adding new features
- Keep docstrings up to date
- Add examples where helpful
- Update README.md for significant changes

## License

By contributing, you agree that your contributions will be licensed under the project's [MIT License](LICENSE).
