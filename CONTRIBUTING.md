# Contributing to NeuroLinux

Thank you for your interest in contributing to NeuroLinux! This document provides guidelines and instructions for contributing.

## Code of Conduct

We are committed to providing a welcoming and inclusive environment for all contributors. Please be respectful and professional in all interactions.

## How to Contribute

### Reporting Bugs

1. Check if the bug has already been reported in Issues
2. If not, create a new issue with:
   - Clear description of the bug
   - Steps to reproduce
   - Expected vs actual behavior
   - Environment details (OS, version, hardware)
   - Logs or screenshots if applicable

### Suggesting Features

1. Check if the feature has been suggested
2. Create a new issue with:
   - Clear description of the feature
   - Use cases and benefits
   - Potential implementation approach
   - Any relevant examples or mockups

### Contributing Code

1. **Fork the repository**
2. **Create a feature branch**
   ```bash
   git checkout -b feature/your-feature-name
   ```

3. **Make your changes**
   - Write clean, readable code
   - Follow the project's code style
   - Add tests for new functionality
   - Update documentation

4. **Test your changes**
   ```bash
   # Run tests
   cargo test  # For Rust code
   pytest      # For Python code
   go test     # For Go code
   ```

5. **Commit your changes**
   - Use conventional commit messages
   ```
   feat(component): add new feature
   fix(component): fix bug description
   docs(component): update documentation
   ```

6. **Push to your fork**
   ```bash
   git push origin feature/your-feature-name
   ```

7. **Create a Pull Request**
   - Provide a clear description
   - Reference related issues
   - Explain the changes made
   - Include any testing details

## Development Setup

See [Development Guide](docs/development.md) for detailed setup instructions.

Quick start:
```bash
cd ~/Desktop/NeuroLinux
./setup.sh
```

## Code Style

### Python
- Follow PEP 8
- Use type hints
- Run `black` and `isort`

### Rust
- Follow Rust standard conventions
- Run `cargo fmt` and `cargo clippy`

### Go
- Follow Go standard conventions
- Run `go fmt` and `go vet`

## Testing

All code contributions must include appropriate tests:

- **Unit tests**: Test individual functions/methods
- **Integration tests**: Test component interactions
- **End-to-end tests**: Test complete workflows

## Documentation

- Update relevant documentation for any changes
- Add docstrings/comments for new code
- Update API references if needed
- Add examples where appropriate

## Review Process

1. Maintainers will review your PR
2. Address any feedback or requested changes
3. Once approved, your PR will be merged

## License

By contributing to NeuroLinux, you agree that your contributions will be licensed under the MIT License.

## Questions?

If you have questions:
- Check the documentation
- Ask in GitHub Discussions (coming soon)
- Join our Discord (coming soon)

Thank you for contributing to NeuroLinux! 🚀
