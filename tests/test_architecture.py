"""Keep reusable document/input mechanics independent of SAS platform rules."""
import ast
from importlib.util import resolve_name


def test_shared_mechanics_do_not_import_platform_implementations(pytestconfig):
    root = pytestconfig.rootpath
    shared = [root/'app'/name for name in (
        'documents', 'source_files.py', 'redaction.py', 'questionnaire.py', 'provenance.py',
    )]
    violations = []
    for component in shared:
        paths = component.rglob('*.py') if component.is_dir() else [component]
        for path in paths:
            module = '.'.join(path.relative_to(root).with_suffix('').parts)
            package = module.removesuffix('.__init__') if path.stem == '__init__' else module.rpartition('.')[0]
            for node in ast.walk(ast.parse(path.read_text(), filename=str(path))):
                if isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom):
                    name = resolve_name('.' * node.level + (node.module or ''), package) if node.level else node.module
                    names = [name, *(name + '.' + alias.name for alias in node.names)]
                else:
                    continue
                if any(name == 'app.platforms' or name.startswith('app.platforms.') for name in names):
                    violations.append(f'{path.relative_to(root)}:{node.lineno}')
    assert not violations, 'Shared mechanics depend on platform implementations: ' + ', '.join(violations)
