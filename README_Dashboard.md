# Dashboard Interativo de Análise de Bugs

## Descrição
Este dashboard foi desenvolvido para analisar dados de bugs e tickets de desenvolvimento, fornecendo visualizações interativas e métricas importantes para acompanhamento de projetos.

## Recursos Implementados

### 1. Cards de Métricas
- **Total de Itens**: Mostra a quantidade total de itens filtrados
- **Média da Data de Criação**: Calcula a média das datas de criação dos itens
- **Simulado em Homologação (Sim/Não)**: Contadores separados para itens em homologação

### 2. Filtros Interativos
- **Tipo de Item**: Filtro por tipo de item (tipoItem)
- **Sprint**: Filtro por sprint específica
- **Período**: Filtro por intervalo de datas de criação

### 3. Gráficos
- **Gráfico de Barras**: Total de itens por tipo
- **Gráfico Horizontal**: Top 10 componentes com mais itens

### 4. Tabela de Dados
- Lista detalhada dos itens filtrados
- Mostra colunas: resumo, tipoItem, sprint, dataCriacao, simuladoHomologacao, componentes
- Limitada a 20 itens para melhor performance

### 5. Informações do Dataset
- Lista de colunas disponíveis
- Estatísticas gerais do dataset
- Período de cobertura dos dados

## Como Usar

1. **Instalar dependências**:
   ```bash
   pip install streamlit pandas matplotlib seaborn openpyxl
   ```

2. **Executar o dashboard**:
   ```bash
   streamlit run dashboard_final.py
   ```

3. **Usar os filtros**:
   - Use a barra lateral para aplicar filtros
   - Os gráficos e métricas são atualizados automaticamente
   - A tabela mostra apenas os dados filtrados

## Estrutura dos Dados
O dashboard espera um arquivo Excel com as seguintes colunas:
- `tipoItem`: Tipo do item (Bug, Task, etc.)
- `chave`: Identificador único
- `resumo`: Descrição do item
- `sprint`: Sprint associada
- `componentes`: Componente do sistema
- `dataCriacao`: Data de criação
- `simuladoHomologacao`: Status de homologação (Sim/Não)
- `bugResolvidoRecente`: Status de resolução
- `dataResolvido`: Data de resolução
- `sprintTicketPai`: Sprint do ticket pai

## Tecnologias Utilizadas
- **Streamlit**: Framework para criação do dashboard
- **Pandas**: Manipulação e análise de dados
- **Matplotlib**: Criação de gráficos
- **Seaborn**: Visualizações estatísticas
- **OpenPyXL**: Leitura de arquivos Excel

## Melhorias Futuras
- Adicionar mais tipos de gráficos (pizza, linha temporal)
- Implementar exportação de relatórios
- Adicionar filtros por componente
- Criar dashboard responsivo para mobile

