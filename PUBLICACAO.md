# Publicar a dashboard para a equipe

Esta aplicação é Streamlit e executa Python no servidor. A publicação usa `dashboard_final.py`. Ao abrir uma sessão, a dashboard busca o CSV público da aba `Página1` da planilha "Dados para Retro" no Google Drive. O botão **Atualizar dados do Drive** busca uma nova cópia durante a mesma sessão. O upload manual `.xlsx` continua disponível e substitui os dados do Drive apenas nessa sessão.

O upload manual vale apenas para a sessão da pessoa que está usando a dashboard. Ao encerrar a sessão, o novo acesso busca os dados do Drive novamente. A apresentação pode ser feita por uma pessoa às demais, sem armazenamento compartilhado no aplicativo.

## Preparação

1. O repositório [lucascarvalho-qw/metrica_retro](https://github.com/lucascarvalho-qw/metrica_retro) está privado e não contém planilhas na versão atual. As planilhas enviadas antes permanecem no histórico do Git. Não torne o repositório público novamente sem revisar esse histórico.
2. Em [Streamlit Community Cloud](https://share.streamlit.io/), conecte o GitHub com acesso ao repositório privado e crie um aplicativo a partir de `lucascarvalho-qw/metrica_retro`, branch `main`, arquivo `dashboard_final.py`. Em **Advanced settings**, selecione **Python 3.13** antes de implantar; as dependências fixadas foram testadas nessa versão.
3. Em *Advanced settings* / *Secrets*, defina `OPENAI_API_KEY = "..."` para habilitar a análise por IA. Sem a chave, a dashboard abre com os demais recursos.
4. Em *Settings > Sharing*, configure **This app is public and searchable** e compartilhe o endereço `https://<nome>.streamlit.app` gerado pelo serviço. A opção pública não exige login e pode ser encontrada por outras pessoas, inclusive fora da equipe. Não existe restrição real a “somente quem possui o link”. Nunca envie `.streamlit/secrets.toml` ao GitHub.

O aplicativo abre com dados fictícios de exemplo até que alguém envie um Excel. A chave de IA será compartilhada entre todos os visitantes do aplicativo e cada execução do recurso poderá gerar custo de API; defina orçamento e permissões de uso conforme a política da empresa. Os dados usados na análise de IA são enviados à API configurada pelo código.

Para validar localmente antes de publicar:

```powershell
python -m pip install -r requirements.txt
python -m streamlit run dashboard_final.py
```

## Prévia do novo visual

Execute `python -m streamlit run dashboard_preview.py` para comparar o novo tema com a aplicação atual. A prévia usa o mesmo processamento e os mesmos dados; apenas o CSS muda. No Streamlit Community Cloud, você também pode criar um segundo app do mesmo repositório com `dashboard_preview.py` como arquivo principal, mantendo o app atual em `dashboard_final.py`.

## Atenção ao repositório existente

O repositório esteve público enquanto continha planilhas. Torná-lo privado agora restringe novos acessos, mas não desfaz cópias feitas antes. Se a política interna exigir remoção integral do histórico, revise isso com os responsáveis pelos dados.
