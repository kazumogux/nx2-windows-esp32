#include "tcp_relay.h"

#include <errno.h>
#include <stdlib.h>
#include <string.h>

#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "freertos/task.h"
#include "lwip/err.h"
#include "netif/etharp.h"
#include "lwip/ip4_addr.h"
#include "lwip/netif.h"
#include "lwip/pbuf.h"
#include "lwip/sockets.h"
#include "proto.h"
#include "radio_ap.h"
#include "usb_link.h"

// Skeleton implementation: listener tasks + per-connection RX tasks
// relaying to USB with credit-based flow control. Buffer sizes and
// credit windows are initial values to tune at gate 3.

#define RELAY_RX_CHUNK 8192
// TX queue per connection (PSRAM). Initial host credit equals the
// queue capacity; credit is re-granted only as the TX task drains
// bytes into lwIP, so queued+inflight never exceeds capacity.
#define RELAY_TX_QUEUE_CAP 262144
#define RELAY_INITIAL_CREDIT RELAY_TX_QUEUE_CAP
#define RELAY_CREDIT_BATCH 32768
#define RELAY_TX_CHUNK 4096

static const char *TAG = "tcp_relay";

typedef struct {
    int used;
    int reserved; // slot claimed, init not finished (used==0)
    int closing;
    int sock;
    uint16_t port;
    uint32_t credit_pending; // drained bytes not yet re-granted
    uint32_t rx_credit; // peer -> host bytes host lets us forward
    SemaphoreHandle_t lock;
    // Host -> peer queue, drained by a dedicated TX task. The USB
    // RX task must never block in lwIP send(): before fw 0.4.0 it
    // did, so a stalled peer froze all USB commands (credit, ARP,
    // stats) and a SO_SNDTIMEO expiry silently dropped the tail
    // of a 16 KiB frame, corrupting the TCP stream (nim then
    // waits forever for bytes that will never arrive).
    uint8_t *tx_queue;
    uint32_t tx_head; // dequeue offset
    uint32_t tx_tail; // enqueue offset
    uint32_t tx_count;
    SemaphoreHandle_t tx_data_sem;
    uint64_t tx_sent_total;
    uint64_t tx_enqueued_total;
    int64_t last_send_ms;
    int64_t last_enqueue_ms;
    int64_t last_rx_ms;
    int last_send_errno;
} relay_conn_t;

static uint8_t s_peer_ip[4];
static uint8_t s_peer_mac[6];
static int s_peer_valid;
static int64_t s_last_arp_ms;

static int64_t now_ms(void) { return esp_timer_get_time() / 1000; }

static relay_conn_t s_conns[TCP_RELAY_MAX_CONN];

static int alloc_conn(void)
{
    for (int i = 0; i < TCP_RELAY_MAX_CONN; i++) {
        if (s_conns[i].used || s_conns[i].reserved) {
            continue;
        }
        // Claim first (two listen tasks accept concurrently),
        // publish used=1 only after lock/sem/queue exist, so
        // watchdog/send/stop never see a half-initialised slot.
        s_conns[i].reserved = 1;
        s_conns[i].closing = 0;
        s_conns[i].sock = -1;
        s_conns[i].rx_credit = RELAY_INITIAL_CREDIT;
        s_conns[i].credit_pending = 0;
        s_conns[i].tx_head = s_conns[i].tx_tail = 0;
        s_conns[i].tx_count = 0;
        s_conns[i].tx_sent_total = 0;
        s_conns[i].tx_enqueued_total = 0;
        s_conns[i].last_send_ms = now_ms();
        s_conns[i].last_enqueue_ms = 0;
        s_conns[i].last_rx_ms = 0;
        s_conns[i].last_send_errno = 0;
        if (s_conns[i].lock == NULL) {
            s_conns[i].lock = xSemaphoreCreateMutex();
        }
        if (s_conns[i].tx_data_sem == NULL) {
            s_conns[i].tx_data_sem = xSemaphoreCreateBinary();
        }
        if (s_conns[i].tx_queue == NULL) {
            // Explicit PSRAM: plain malloc(1 MiB) depends on
            // SPIRAM_USE_MALLOC config; never take internal RAM.
            s_conns[i].tx_queue = heap_caps_malloc(
                RELAY_TX_QUEUE_CAP, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
        }
        if (s_conns[i].lock == NULL || s_conns[i].tx_data_sem == NULL ||
            s_conns[i].tx_queue == NULL) {
            usb_link_log("relay alloc failed conn=%d lock=%p sem=%p "
                         "queue=%p heap=%u psram=%u",
                         i, s_conns[i].lock, s_conns[i].tx_data_sem,
                         s_conns[i].tx_queue,
                         (unsigned)esp_get_free_heap_size(),
                         (unsigned)heap_caps_get_free_size(
                             MALLOC_CAP_SPIRAM));
            s_conns[i].reserved = 0;
            return -1;
        }
        s_conns[i].used = 1;
        return i;
    }
    return -1;
}

static void conn_rx_task(void *arg)
{
    int conn_id = (int)(intptr_t)arg;
    relay_conn_t *c = &s_conns[conn_id];
    // Per-connection buffer: LCS (55555) and nim (55556) RX tasks
    // run concurrently during delivery; a shared static buffer
    // would corrupt both streams.
    uint8_t *buf = malloc(1 + RELAY_RX_CHUNK);
    if (buf == NULL) {
        close(c->sock);
        c->sock = -1;
        c->used = 0;
        c->reserved = 0;
        vTaskDelete(NULL);
        return;
    }
    for (;;) {
        // Honor host-granted RX credit so a fast peer cannot
        // overrun the USB link / host buffers.
        while (c->rx_credit == 0) {
            vTaskDelay(pdMS_TO_TICKS(5));
        }
        size_t want = RELAY_RX_CHUNK;
        if (want > c->rx_credit) {
            want = c->rx_credit;
        }
        int n = recv(c->sock, buf + 1, want, 0);
        if (n > 0) {
            c->rx_credit -= (uint32_t)n;
            c->last_rx_ms = now_ms();
        }
        if (n <= 0) {
            break;
        }
        buf[0] = (uint8_t)conn_id;
        usb_link_send(EVT_STREAM_DATA, 0, buf, 1 + (size_t)n);
    }
    uint8_t payload[2] = {(uint8_t)conn_id, 0};
    usb_link_send(EVT_TCP_CLOSED, 0, payload, sizeof(payload));
    free(buf);
    c->closing = 1;
    if (c->tx_data_sem != NULL) {
        xSemaphoreGive(c->tx_data_sem);
    }
    close(c->sock);
    c->sock = -1;
    // used is cleared by the TX task once it has exited, so the
    // slot/queue cannot be reused under it.
    vTaskDelete(NULL);
}

static void conn_tx_task(void *arg)
{
    int conn_id = (int)(intptr_t)arg;
    relay_conn_t *c = &s_conns[conn_id];
    uint8_t *buf = malloc(RELAY_TX_CHUNK);
    if (buf == NULL) {
        c->used = 0;
        c->reserved = 0;
        vTaskDelete(NULL);
        return;
    }
    for (;;) {
        xSemaphoreTake(c->lock, portMAX_DELAY);
        uint32_t count = c->tx_count;
        int closing = c->closing;
        int sock = c->sock;
        xSemaphoreGive(c->lock);
        if (count == 0) {
            if (closing || sock < 0) {
                break;
            }
            xSemaphoreTake(c->tx_data_sem, pdMS_TO_TICKS(200));
            continue;
        }
        if (sock < 0) {
            break;
        }
        // Dequeue one chunk (queue memory stays allocated for the
        // slot lifetime; no free/reuse race with enqueue).
        xSemaphoreTake(c->lock, portMAX_DELAY);
        size_t chunk = c->tx_count;
        if (chunk > RELAY_TX_CHUNK) {
            chunk = RELAY_TX_CHUNK;
        }
        size_t first = RELAY_TX_QUEUE_CAP - c->tx_head;
        if (first > chunk) {
            first = chunk;
        }
        memcpy(buf, c->tx_queue + c->tx_head, first);
        if (chunk > first) {
            memcpy(buf + first, c->tx_queue, chunk - first);
        }
        c->tx_head = (c->tx_head + (uint32_t)chunk) % RELAY_TX_QUEUE_CAP;
        c->tx_count -= (uint32_t)chunk;
        xSemaphoreGive(c->lock);

        size_t sent = 0;
        int fatal = 0;
        while (sent < chunk) {
            int n = send(sock, buf + sent, chunk - sent, 0);
            if (n > 0) {
                sent += (size_t)n;
                c->last_send_ms = now_ms();
                c->tx_sent_total += (uint64_t)n;
                continue;
            }
            int e = errno;
            c->last_send_errno = e;
            if (e == EAGAIN || e == EWOULDBLOCK || e == ETIMEDOUT ||
                e == EINTR) {
                // Peer window closed / transient: retry, never
                // drop. Watchdog logs + ARP-refreshes meanwhile.
                if (c->closing) {
                    fatal = 1;
                    break;
                }
                vTaskDelay(pdMS_TO_TICKS(100));
                continue;
            }
            usb_link_log("relay tx fatal conn=%d port=%d errno=%d "
                         "sent_total=%llu queued=%u",
                         conn_id, c->port, e,
                         (unsigned long long)c->tx_sent_total,
                         (unsigned)c->tx_count);
            fatal = 1;
            break;
        }
        xSemaphoreTake(c->lock, portMAX_DELAY);
        c->credit_pending += (uint32_t)sent;
        uint32_t credit = 0;
        if (c->credit_pending >= RELAY_CREDIT_BATCH ||
            c->tx_count == 0) {
            credit = c->credit_pending;
            c->credit_pending = 0;
        }
        xSemaphoreGive(c->lock);
        if (credit > 0 && !fatal) {
            uint8_t payload[5];
            payload[0] = (uint8_t)conn_id;
            memcpy(payload + 1, &credit, 4);
            usb_link_send(EVT_STREAM_CREDIT, 0, payload, sizeof(payload));
        }
        if (!fatal && c->port == 55556 && sent > 0) {
            // Pace bulk flow ~340 KiB/s: flooding lwIP/Wi-Fi queues
            // made the peer stop ACKing (stall at 7.5 MiB fw0.4.1).
            vTaskDelay(pdMS_TO_TICKS(12));
        }
        if (fatal) {
            c->closing = 1;
            if (c->sock >= 0) {
                shutdown(c->sock, SHUT_RDWR);
            }
            break;
        }
    }
    free(buf);
    c->used = 0;
    c->reserved = 0;
    vTaskDelete(NULL);
}

static void watchdog_task(void *arg)
{
    (void)arg;
    for (;;) {
        vTaskDelay(pdMS_TO_TICKS(1000));
        int64_t now = now_ms();
        int any_used = 0;
        for (int i = 0; i < TCP_RELAY_MAX_CONN; i++) {
            relay_conn_t *c = &s_conns[i];
            if (!c->used || c->lock == NULL || c->tx_queue == NULL) {
                continue;
            }
            any_used = 1;
            if (c->tx_count > 0 && now - c->last_send_ms >= 5000) {
                usb_link_log(
                    "relay stall conn=%d port=%d queued=%u "
                    "enqueued=%llu sent=%llu last_send_ago_ms=%lld "
                    "last_rx_ago_ms=%lld credit_pending=%u errno=%d "
                    "heap=%u psram=%u sndbuf=32768 wnd=32768 mss=1200",
                    i, c->port, (unsigned)c->tx_count,
                    (unsigned long long)c->tx_enqueued_total,
                    (unsigned long long)c->tx_sent_total,
                    (long long)(now - c->last_send_ms),
                    (long long)(c->last_rx_ms ? now - c->last_rx_ms : -1),
                    (unsigned)c->credit_pending, c->last_send_errno,
                    (unsigned)esp_get_free_heap_size(),
                    (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM));
                // Recovery attempt: refresh ARP both ways in case
                // the entry expired mid-transfer (delivery mode
                // stops the host ARP resends).
                if (s_peer_valid && now - s_last_arp_ms >= 10000) {
                    s_last_arp_ms = now;
                    tcp_relay_set_peer(s_peer_ip, s_peer_mac);
                }
            }
        }
        // Periodic ARP refresh while a peer session is up: lwIP
        // ARP entries age out (~300 s) during a long transfer.
        if (any_used && s_peer_valid && now - s_last_arp_ms >= 60000) {
            s_last_arp_ms = now;
            tcp_relay_set_peer(s_peer_ip, s_peer_mac);
        }
    }
}

typedef struct {
    uint16_t port;
} listen_arg_t;

static void listen_task(void *arg)
{
    uint16_t port = ((listen_arg_t *)arg)->port;
    int lsock = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    if (lsock < 0) {
        ESP_LOGE(TAG, "socket() failed for port %d", port);
        vTaskDelete(NULL);
        return;
    }
    int one = 1;
    setsockopt(lsock, SOL_SOCKET, SO_REUSEADDR, &one, sizeof(one));
    struct sockaddr_in addr = {
        .sin_family = AF_INET,
        .sin_port = htons(port),
        .sin_addr.s_addr = htonl(INADDR_ANY),
    };
    if (bind(lsock, (struct sockaddr *)&addr, sizeof(addr)) != 0 ||
        listen(lsock, 2) != 0) {
        ESP_LOGE(TAG, "bind/listen failed for port %d", port);
        close(lsock);
        vTaskDelete(NULL);
        return;
    }
    ESP_LOGI(TAG, "listening on %d", port);
    for (;;) {
        struct sockaddr_in peer;
        socklen_t peer_len = sizeof(peer);
        int sock = accept(lsock, (struct sockaddr *)&peer, &peer_len);
        if (sock < 0) {
            continue;
        }
        int conn_id = alloc_conn();
        if (conn_id < 0) {
            close(sock);
            continue;
        }
        // Bulk port: Nagle ON (coalesce, conservative). LCS: nodelay.
        int nodelay = (port == 55556) ? 0 : 1;
        setsockopt(sock, IPPROTO_TCP, TCP_NODELAY, &nodelay, sizeof(nodelay));
        int sndbuf = 32768;
        setsockopt(sock, SOL_SOCKET, SO_SNDBUF, &sndbuf, sizeof(sndbuf));
        int rcvbuf = 32768;
        setsockopt(sock, SOL_SOCKET, SO_RCVBUF, &rcvbuf, sizeof(rcvbuf));
        struct timeval snd_to = {.tv_sec = 5, .tv_usec = 0};
        setsockopt(sock, SOL_SOCKET, SO_SNDTIMEO, &snd_to, sizeof(snd_to));
        s_conns[conn_id].sock = sock;
        s_conns[conn_id].port = port;

        uint8_t payload[1 + 2 + 4 + 2];
        payload[0] = (uint8_t)conn_id;
        memcpy(payload + 1, &port, 2);
        memcpy(payload + 3, &peer.sin_addr.s_addr, 4);
        uint16_t peer_port = ntohs(peer.sin_port);
        memcpy(payload + 7, &peer_port, 2);
        usb_link_send(EVT_TCP_ACCEPT, 0, payload, sizeof(payload));

        // Grant initial TX credit to the host.
        uint8_t credit_payload[5];
        credit_payload[0] = (uint8_t)conn_id;
        uint32_t credit = RELAY_INITIAL_CREDIT;
        memcpy(credit_payload + 1, &credit, 4);
        usb_link_send(EVT_STREAM_CREDIT, 0, credit_payload,
                      sizeof(credit_payload));

        BaseType_t tx_ok = xTaskCreatePinnedToCore(
            conn_tx_task, "tcp_tx", 8192,
            (void *)(intptr_t)conn_id, 9, NULL, 1);
        BaseType_t rx_ok = xTaskCreatePinnedToCore(
            conn_rx_task, "tcp_rx", 8192,
            (void *)(intptr_t)conn_id, 9, NULL, 1);
        if (tx_ok != pdPASS || rx_ok != pdPASS) {
            usb_link_log("relay task create failed conn=%d tx=%d rx=%d",
                         conn_id, (int)tx_ok, (int)rx_ok);
            s_conns[conn_id].closing = 1;
            shutdown(sock, SHUT_RDWR);
            if (tx_ok != pdPASS) {
                // No TX task to release the slot.
                close(sock);
                s_conns[conn_id].sock = -1;
                s_conns[conn_id].used = 0;
                s_conns[conn_id].reserved = 0;
            }
        }
    }
}

esp_err_t tcp_relay_init(void)
{
    memset(s_conns, 0, sizeof(s_conns));
    xTaskCreatePinnedToCore(watchdog_task, "relay_wd", 8192, NULL, 5,
                            NULL, 0);
    return ESP_OK;
}

esp_err_t tcp_relay_listen(uint16_t port)
{
    static listen_arg_t args[2];
    static int arg_count;
    for (int i = 0; i < arg_count; i++) {
        if (args[i].port == port) {
            return ESP_OK; // already listening (55555/55556)
        }
    }
    if (arg_count >= 2) {
        return ESP_ERR_NO_MEM;
    }
    args[arg_count].port = port;
    BaseType_t ok = xTaskCreatePinnedToCore(listen_task, "tcp_listen", 6144,
                                            &args[arg_count], 9, NULL, 1);
    arg_count++;
    return ok == pdPASS ? ESP_OK : ESP_ERR_NO_MEM;
}

esp_err_t tcp_relay_send(uint8_t conn_id, const uint8_t *data, size_t len)
{
    if (conn_id >= TCP_RELAY_MAX_CONN || !s_conns[conn_id].used ||
        s_conns[conn_id].lock == NULL ||
        s_conns[conn_id].tx_queue == NULL ||
        s_conns[conn_id].tx_data_sem == NULL ||
        s_conns[conn_id].sock < 0 || s_conns[conn_id].closing) {
        return ESP_ERR_INVALID_STATE;
    }
    relay_conn_t *c = &s_conns[conn_id];
    xSemaphoreTake(c->lock, portMAX_DELAY);
    if (len > RELAY_TX_QUEUE_CAP - c->tx_count) {
        // Host violated credit. Never silently drop stream bytes:
        // fail loudly and close so the host aborts visibly.
        uint32_t queued = c->tx_count;
        xSemaphoreGive(c->lock);
        usb_link_log("relay tx queue full conn=%d port=%d queued=%u "
                     "len=%u enqueued=%llu sent=%llu",
                     conn_id, c->port, (unsigned)queued, (unsigned)len,
                     (unsigned long long)c->tx_enqueued_total,
                     (unsigned long long)c->tx_sent_total);
        c->closing = 1;
        if (c->sock >= 0) {
            shutdown(c->sock, SHUT_RDWR);
        }
        return ESP_ERR_NO_MEM;
    }
    size_t first = RELAY_TX_QUEUE_CAP - c->tx_tail;
    if (first > len) {
        first = len;
    }
    memcpy(c->tx_queue + c->tx_tail, data, first);
    if (len > first) {
        memcpy(c->tx_queue, data + first, len - first);
    }
    c->tx_tail = (c->tx_tail + (uint32_t)len) % RELAY_TX_QUEUE_CAP;
    c->tx_count += (uint32_t)len;
    c->tx_enqueued_total += len;
    c->last_enqueue_ms = now_ms();
    xSemaphoreGive(c->lock);
    xSemaphoreGive(c->tx_data_sem);
    return ESP_OK;
}

esp_err_t tcp_relay_close(uint8_t conn_id)
{
    if (conn_id >= TCP_RELAY_MAX_CONN || !s_conns[conn_id].used) {
        return ESP_ERR_INVALID_STATE;
    }
    if (s_conns[conn_id].sock >= 0) {
        shutdown(s_conns[conn_id].sock, SHUT_RDWR);
    }
    return ESP_OK;
}

void tcp_relay_grant_credit(uint8_t conn_id, uint32_t credit)
{
    if (conn_id < TCP_RELAY_MAX_CONN && s_conns[conn_id].used) {
        s_conns[conn_id].rx_credit += credit;
    }
}

esp_err_t tcp_relay_set_peer(const uint8_t ip[4], const uint8_t mac[6])
{
    memcpy(s_peer_ip, ip, 4);
    memcpy(s_peer_mac, mac, 6);
    s_peer_valid = 1;
    s_last_arp_ms = now_ms();
    // ESP-IDF v6.1 hardcodes ETHARP_SUPPORT_STATIC_ENTRIES=0 in
    // lwipopts.h, so etharp_add_static_entry is unavailable without
    // patching the IDF tree. Instead inject a synthetic ARP reply
    // ("peer_ip is-at peer_mac") into the AP netif input path;
    // lwIP's etharp_input creates/updates the table entry from it
    // exactly as for a reply received over the air. This does not
    // depend on the peer answering ARP (its requests are ToDS=0
    // broadcasts the AP data path drops).
    struct netif *netif = radio_ap_get_lwip_netif();
    if (netif == NULL || netif->input == NULL) {
        return ESP_ERR_INVALID_STATE;
    }
    uint8_t ap_mac[6];
    uint8_t host_ip[4];
    radio_ap_get_mac(ap_mac);
    radio_ap_get_host_ip(host_ip);

    // Ethernet + ARP reply, 42 bytes.
    uint8_t frame[42];
    memcpy(frame + 0, ap_mac, 6);      // dst
    memcpy(frame + 6, mac, 6);         // src
    frame[12] = 0x08;
    frame[13] = 0x06;                  // Ethertype ARP
    uint8_t *arp = frame + 14;
    arp[0] = 0x00; arp[1] = 0x01;      // htype Ethernet
    arp[2] = 0x08; arp[3] = 0x00;      // ptype IPv4
    arp[4] = 6;                        // hlen
    arp[5] = 4;                        // plen
    arp[6] = 0x00; arp[7] = 0x02;      // oper reply
    memcpy(arp + 8, mac, 6);           // sha = peer MAC
    memcpy(arp + 14, ip, 4);           // spa = peer IP
    memcpy(arp + 18, ap_mac, 6);       // tha = AP MAC
    memcpy(arp + 24, host_ip, 4);      // tpa = host IP

    struct pbuf *p = pbuf_alloc(PBUF_RAW, sizeof(frame), PBUF_RAM);
    if (p == NULL) {
        return ESP_ERR_NO_MEM;
    }
    if (pbuf_take(p, frame, sizeof(frame)) != ERR_OK) {
        pbuf_free(p);
        return ESP_FAIL;
    }
    // netif->input takes ownership of p on success and on failure
    // (lwIP convention: input function frees or queues it).
    err_t err = netif->input(p, netif);
    ESP_LOGI(TAG, "synthetic ARP reply injected: %d", (int)err);

    // Also trigger a real ARP request as a belt-and-braces measure;
    // if the peer does answer via the data path, the entry is
    // refreshed with the same values.
    ip4_addr_t ipaddr;
    memcpy(&ipaddr.addr, ip, 4);
    etharp_request(netif, &ipaddr);
    return err == ERR_OK ? ESP_OK : ESP_FAIL;
}

void tcp_relay_stop_all(void)
{
    for (int i = 0; i < TCP_RELAY_MAX_CONN; i++) {
        if (s_conns[i].used && s_conns[i].sock >= 0) {
            s_conns[i].closing = 1;
            shutdown(s_conns[i].sock, SHUT_RDWR);
            if (s_conns[i].tx_data_sem != NULL) {
                xSemaphoreGive(s_conns[i].tx_data_sem);
            }
        }
    }
    // TODO(gate2): also stop listener tasks on AP_STOP.
}
