"""Interface Streamlit do ETL_2.0. Só desenha e coleta: a lógica está em
`censo_etl` (o núcleo nunca importa streamlit) e em `censo_etl.servico`.

    app.py            ponto de entrada (streamlit run app.py): navegação
    interface/tema.py aparência (CSS em estilo.css, cores em .streamlit/config.toml)
    interface/estado.py   sessão tipada (arquivos e escolhas fora dos widgets)
    interface/insumos.py  da sessão para o núcleo
    interface/componentes.py  peças reutilizadas
    interface/telas/  uma tela por arquivo; interface/paginas/ só as chama
"""
