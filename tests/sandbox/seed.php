<?php
// Executed by WP-CLI in a throwaway Docker network only.
if (get_option('siteurl') !== 'https://shop') { throw new Exception('Unexpected site'); }
global $wpdb;
$key = 'ck_' . wc_rand_hash();
$secret = 'cs_' . wc_rand_hash();
$wpdb->insert($wpdb->prefix . 'woocommerce_api_keys', [
    'user_id' => get_user_by('login', 'demo')->ID, 'description' => 'Temporary sandbox',
    'permissions' => 'read_write', 'consumer_key' => wc_api_hash($key),
    'consumer_secret' => $secret, 'truncated_key' => substr($key, -7)
]);
file_put_contents('/tmp/demo.json', json_encode([$key, $secret]));
foreach (['CANVAS-BLUE', 'CORD-10M', 'HOOK-03'] as $sku) {
    $product = new WC_Product_Simple();
    $product->set_name($sku);
    $product->set_sku($sku);
    $product->set_regular_price('25');
    $product->set_manage_stock(true);
    $product->set_stock_quantity(12);
    $product->set_status('publish');
    $product->save();
    if ($sku === 'CANVAS-BLUE') {
        $order = wc_create_order();
        $order->add_product($product, 2);
        $order->calculate_totals();
        $order->update_status('processing');
        $order->save();
    }
}
flush_rewrite_rules(true);
