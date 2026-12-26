
#include "xparameters.h"
#include "xil_io.h"
#include "xil_printf.h"

extern char inbyte(void);

#define GPIO_DATA   0x41200000U

#define GT_LO       0xF8F00200U
#define GT_CTRL     0xF8F00208U

#define CPU_MHZ     667U
#define GT_HZ       (CPU_MHZ * 1000000U / 2U)
#define BIT_TICKS   (GT_HZ / 115200U)

#define IMAGE_SIZE  784U

static unsigned char img[IMAGE_SIZE];

/* Wait for the required number of Global Timer ticks */
static void wait_ticks(unsigned int ticks)
{
    unsigned int start = Xil_In32(GT_LO);
    unsigned int guard = 0U;

    while ((unsigned int)(Xil_In32(GT_LO) - start) < ticks)
    {
        if (++guard > 50000000U)
        {
            xil_printf("GT_STUCK\r\n");
            return;
        }
    }
}

/* Send one UART byte to the FPGA through AXI GPIO */
static void send_byte(unsigned char data)
{
    /* Start bit */
    Xil_Out32(GPIO_DATA, 0U);
    wait_ticks(BIT_TICKS);

    /* 8 data bits, least significant bit first */
    for (int i = 0; i < 8; i++)
    {
        Xil_Out32(GPIO_DATA, (data >> i) & 1U);
        wait_ticks(BIT_TICKS);
    }

    /* Stop bit */
    Xil_Out32(GPIO_DATA, 1U);
    wait_ticks(BIT_TICKS);
}
static void fpga_reset(void)
{
    Xil_Out32(0xF8000008U, 0xDF0DU);   /* unlock control registers */
    Xil_Out32(0xF8000240U, 1U);        /* FPGA reset ON  */
    wait_ticks(3330U);                 /* 10 us */
    Xil_Out32(0xF8000240U, 0U);        /* FPGA reset OFF */
    wait_ticks(666U);                  /* 2 us */
    Xil_Out32(GPIO_DATA, 1U);          /* rx line HIGH = idle */
    wait_ticks(66600U);                /* 200 us */
}
int main(void)
{
    /* Enable Global Timer */
    Xil_Out32(GT_CTRL, 0x1U);

    /* Keep FPGA UART input HIGH when idle */
    Xil_Out32(GPIO_DATA, 1U);

    xil_printf("\r\nMNIST BOARD STARTED\r\n");

    while (1)
    {
        /* Tell Python that the board is ready */
        xil_printf("READY\r\n");
        while (Xil_In32(0xE000102CU) & 2U)      /* no byte from PC yet */
        {
            static unsigned int last = 0U;
            if (Xil_In32(GT_LO) - last > 333000000U)   /* 1 second */
            {
                xil_printf("READY\r\n");
                last = Xil_In32(GT_LO);
            }
        }
        
        /* Receive 784 image bytes from Python */
        for (unsigned int i = 0; i < IMAGE_SIZE; i++)
        {
            img[i] = (unsigned char)inbyte();
        }

        xil_printf("RX_DONE\r\n");
        fpga_reset();
        /* Send all 784 pixels to the FPGA */
        for (unsigned int i = 0; i < IMAGE_SIZE; i++)
        {
            send_byte(img[i]);
        }

        /* Tell Python that transmission is complete */
        xil_printf("FPGA_TX_DONE\r\n");
        wait_ticks(333000U);                    /* 1 ms: FPGA calculates */
        xil_printf("DIGIT %d\r\n", (int)(Xil_In32(GPIO_DATA + 8U) & 0xFU));
        xil_printf("OK\r\n");
    }

    return 0;
}
