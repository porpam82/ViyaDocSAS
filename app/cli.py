"""Command-line entry point for installation reports and source review."""
import argparse
import json
from pathlib import Path

from . import workflows


GENERATE_DESCRIPTION = 'Generate a local report using the same extraction path as the website.'
REVIEW_DESCRIPTION = 'Generate a source-attributed report and English automation matrix from a local input folder.'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)

    direct = commands.add_parser('generate', description=GENERATE_DESCRIPTION,
                                 help='Generate a local report from a collection.')
    direct.add_argument('archive', type=Path)
    direct.add_argument('output', type=Path)
    direct.add_argument('--deployment', type=Path)
    direct.add_argument('--deployment-data', type=Path)
    direct.add_argument('--complement', type=Path)
    direct.add_argument('--answers', type=Path, help='JSON answer records or a web answer envelope; no workbook required.')
    direct.add_argument('--version', type=int, default=1)
    direct.set_defaults(command_parser=direct)

    review = commands.add_parser('review', description=REVIEW_DESCRIPTION,
                                 help='Review installation sources and produce a full delivery.')
    review.add_argument('input', type=Path)
    review.add_argument('output', type=Path, help='New output directory; existing directories are never overwritten.')
    review.add_argument('--version', type=int, default=3)
    review.add_argument('--complement', type=Path,
                        help='Use this edited questionnaire instead of the workbook in the input folder; preserve a copy in the delivery.')
    review.add_argument('--answers', type=Path, help='JSON answer records or a web answer envelope; preserves notes, metadata and provenance.')
    review.add_argument('--excel-output', action='store_true', default=None,
                        help='Also produce the existing optional missing-information workbook.')
    review.add_argument('--base-provenance', type=Path, help='Previous provenance JSON containing answers omitted from a missing-information workbook.')
    review.add_argument('--retain-questionnaire-context', action='store_true',
                        help='Retain responses from a different customer as explicitly attributed review values.')
    review.set_defaults(command_parser=review)

    sas94 = commands.add_parser('sas94', help='Collect evidence, consolidate packages and review SAS 9.4 reports.')
    from .platforms.sas94.cli import configure_parser
    configure_parser(sas94)
    sas94.set_defaults(command_parser=sas94)

    args = parser.parse_args(argv)
    try:
        if args.command == 'generate':
            result = workflows.generate_report(args.archive, args.output, deployment=args.deployment,
                                               deployment_data=args.deployment_data,
                                               complement=args.complement, answers_path=args.answers, version=args.version)
            print(f'Relatório: {args.output}\nPontos por esclarecer: {result["pending"]}')
            print(f'Observações viya4-ark: {result["deployment_warnings"]}')
        elif args.command == 'review':
            result = workflows.review_installation_sources(
                args.input, args.output, version=args.version, complement=args.complement,
                answers_path=args.answers, emit_workbook=args.excel_output,
                base_provenance=args.base_provenance,
                retain_questionnaire_context=args.retain_questionnaire_context)
            print(json.dumps(result, indent=2))
        else:
            from .platforms.sas94.cli import execute
            print(json.dumps(execute(args), indent=2, ensure_ascii=False))
    except workflows.WorkflowUsageError as exc:
        args.command_parser.error(str(exc))
    except (ValueError, OSError) as exc:
        if args.command != 'sas94':
            raise
        args.command_parser.error(str(exc))


if __name__ == '__main__':
    main()
