# Introdução

O Comparaí compara preços de supermercados. O usuário busca um produto no site; o backend consulta em paralelo quatro serviços independentes (Atacadão, Carrefour, Mateus e Pão de Açúcar), e cada um busca os preços na API real do seu supermercado. O resultado volta numa lista única, ordenada por preço e com o preço por kg/L.

O sistema continua funcionando quando uma parte falha: usa timeout, nova tentativa, circuit breaker e resultado parcial, e registra cada chamada. Cada serviço permite provocar falhas para testar esses mecanismos.

Este documento traz os requisitos, a arquitetura, os endpoints REST e os mecanismos de tolerância a falhas. Os experimentos estão no relatório experimental, e a instalação no README.md do repositório.
