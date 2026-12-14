# Publicar a dashboard para a equipe

Esta aplicação é Streamlit e executa Python no servidor. A publicação deve usar o arquivo `dashboard_final.py` como ponto de entrada. Cada pessoa pode enviar sua própria planilha `.xlsx` pela interface; o repositório não precisa conter dados reais.

## Preparação

1. Revise os dados já versionados no Git antes de tornar o repositório público. O histórico atual inclui uma planilha `.xlsx`; adicionar `.gitignore` não apaga seu histórico.
2. Use um repositório GitHub **novo e privado**, sem planilhas reais ou chaves. O pacote limpo está na pasta `publicacao-streamlit` deste projeto e contém apenas `dashboard_final.py`, `requirements.txt`, `.streamlit/config.toml` e `.gitignore`.
3. Em [Streamlit Community Cloud](https://share.streamlit.io/), conecte o GitHub, crie um aplicativo a partir desse repositório e selecione `dashboard_final.py` na branch publicada.
4. Em *Advanced settings* / *Secrets*, defina `OPENAI_API_KEY = "..."` para habilitar o botão de análise por IA. Nunca envie `.streamlit/secrets.toml` ao GitHub. A chave usada localmente pode permanecer no arquivo ignorado.
5. Em *Settings > Sharing*, configure **This app is public and searchable** e compartilhe o endereço `https://<nome>.streamlit.app` gerado pelo serviço. A opção pública não exige login e pode ser encontrada por outras pessoas, inclusive fora da equipe. Não existe restrição real a “somente quem possui o link”.

O aplicativo abre com dados fictícios de exemplo até que alguém envie um Excel. A chave de IA será compartilhada entre todos os visitantes do aplicativo e cada execução do recurso poderá gerar custo de API; defina orçamento e permissões de uso conforme a política da empresa. Os dados usados na análise de IA são enviados à API configurada pelo código.

Para validar localmente antes de publicar:

```powershell
python -m pip install -r requirements.txt
python -m streamlit run dashboard_final.py
```

## Atenção ao repositório existente

O repositório local já possui uma planilha versionada e alterações não publicadas na dashboard. Não use um repositório público com dados internos. Caso o repositório atual já seja público, avalie com o responsável pelos dados o histórico que foi exposto e a necessidade de remover o arquivo do histórico e trocar quaisquer credenciais eventualmente publicadas.
