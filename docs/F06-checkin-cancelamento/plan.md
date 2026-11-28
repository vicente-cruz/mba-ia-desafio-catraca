# Plano — F06
1. Serviço `checkin` + testes de precedência e concorrência.
2. Serviço `cancel_event` + testes (transições, irreversibilidade, tardia, concorrência com compra).
3. Views/URLs/templates e registro dos painéis na página de gestão; testes HTTP (R13, papéis).
4. Verificação no Compose com worker real (cancelar antes de 30 s; esperar 45 s).
5. Gates verdes; commits por fase (primeiro commit cedo na branch).
