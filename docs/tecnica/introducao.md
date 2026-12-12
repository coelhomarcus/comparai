# Introdução

O Comparaí é um comparador de preços de supermercados, desenvolvido no Trabalho 2 de Sistemas Distribuídos como evolução do agregador com sockets TCP do Trabalho 1. O usuário pesquisa um produto em um site; um backend consulta, ao mesmo tempo, quatro serviços independentes, um para cada supermercado (Atacadão, Carrefour, Mateus e Pão de Açúcar); e cada serviço busca os preços na API real do seu supermercado. O resultado volta consolidado, ordenado por preço e com o preço por quilo ou litro calculado.

Como cada parte do sistema é um processo separado que se comunica pela rede, a aplicação foi projetada para continuar funcionando quando alguma parte falha: o backend limita o tempo de espera, repete chamadas que falharam por motivo passageiro, deixa de chamar temporariamente um serviço com falhas recorrentes, apresenta resultados parciais e registra cada chamada. Cada serviço permite provocar falhas de forma controlada, para testar esses mecanismos.

Este documento reúne a documentação técnica do sistema:

- **Requisitos:** requisitos funcionais e não funcionais, com o ponto do sistema que atende a cada um;
- **Arquitetura:** componentes e processos, diagramas de arquitetura, casos de uso, sequência e circuit breaker, e a organização do código;
- **Endpoints REST e formato das mensagens:** a escolha do protocolo (REST com JSON), as rotas dos serviços e do backend e exemplos de cada mensagem;
- **Mecanismos de tolerância a falhas:** timeout, nova tentativa, circuit breaker, resultado parcial, registro e simulação de falhas, com a justificativa de cada valor escolhido.

Os experimentos e a análise dos resultados estão no relatório experimental, que acompanha este documento. As instruções de instalação e execução estão no arquivo README.md do repositório.
