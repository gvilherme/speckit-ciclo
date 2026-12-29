package exemplo;

import java.math.BigDecimal;

public class TarifaSaque {
    private static final BigDecimal TARIFA = new BigDecimal("2.50");

    /** @param saquesNoMes saques já feitos no mês, sem contar o atual */
    public BigDecimal calcular(int saquesNoMes, BigDecimal saldoMedio) {
        return saquesNoMes < 4 ? BigDecimal.ZERO : TARIFA;
    }
}
