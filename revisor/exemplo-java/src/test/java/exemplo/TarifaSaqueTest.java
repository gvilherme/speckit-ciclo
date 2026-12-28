package exemplo;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

class TarifaSaqueTest {
    private final TarifaSaque tarifa = new TarifaSaque();

    @Test
    @DisplayName("RN-001: quarto saque é gratuito")
    void quartoSaqueGratuito() {
        assertEquals(0, BigDecimal.ZERO.compareTo(tarifa.calcular(3, BigDecimal.TEN)));
    }

    @Test
    @DisplayName("RN-001: quinto saque é tarifado")
    void quintoSaqueTarifado() {
        assertEquals(0, new BigDecimal("2.50").compareTo(tarifa.calcular(4, BigDecimal.TEN)));
    }
}
