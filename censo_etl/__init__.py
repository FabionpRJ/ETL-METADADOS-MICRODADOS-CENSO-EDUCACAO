"""ETL de metadados do Censo Escolar e do Censo da Educação Superior (INEP) para o World Bank Metadata Editor.

Ponto de entrada da biblioteca: `censo_etl.pipeline.gerar_metadados`.
Especificação completa em docs/especificacao.md.
"""

# Versão do ETL, gravada no bloco `meta` do censo.html (docs/decisoes.md D20).
VERSAO = "2.0"
