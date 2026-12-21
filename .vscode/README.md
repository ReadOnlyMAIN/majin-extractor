# Run Majin Extractor in VS Code

1. Open the repository root in VS Code and install the recommended Python extensions.
2. Run **Python: Select Interpreter** and choose the project environment.
3. In a new integrated terminal, install the desktop dependencies with
   `python -m pip install -r requirements-ui.txt`.
4. Press **F5** to debug **Majin Extractor** or **Ctrl+F5** to run it without debugging.

The single launch configuration starts [main.py](../main.py) in the repository
root. Choose a tool and its paths in the desktop interface. For the former
extraction and texture task, choose **Extract & convert textures** and click
**Run 3 steps**. See the [desktop guide](../README.md#desktop-interface) for details.
