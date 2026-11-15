"""The get-k8s-info archive layout required by Viya source readers."""
from ...source_files import Archive as _Archive


class Archive(_Archive):
    def __init__(self, path):
        super().__init__(
            path,
            required_roots=('versions/', 'kubernetes/'),
            layout_error='O TGZ não contém a estrutura esperada de get-k8s-info (versions e kubernetes).',
        )
