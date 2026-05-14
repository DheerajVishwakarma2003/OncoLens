/* OncoLens — razorpay.js
   Handles Razorpay order creation, checkout, and verification.
   Expects RZP_KEY and USER_EMAIL globals injected via Jinja2. */
'use strict';

const payBtn = document.getElementById('pay-btn');

payBtn && payBtn.addEventListener('click', async () => {
  payBtn.disabled     = true;
  payBtn.textContent  = 'Creating order…';

  try {
    // 1. Create order on backend
    const orderRes  = await fetch('/create-order', { method: 'POST' });
    const orderData = await orderRes.json();

    if (!orderData.id) throw new Error(orderData.error || 'Order creation failed.');

    // 2. Open Razorpay checkout
    const options = {
      key:         RZP_KEY,
      amount:      orderData.amount,
      currency:    orderData.currency || 'INR',
      order_id:    orderData.id,
      name:        'OncoLens',
      description: 'Pro Plan — Unlimited Predictions',
      image:       'data:image/svg+xml,<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><text y=".9em" font-size="90">🔬</text></svg>',
      prefill: {
        email: typeof USER_EMAIL !== 'undefined' ? USER_EMAIL : '',
      },
      theme: { color: '#00d4aa' },
      handler: async function(response) {
        // 3. Verify signature on backend
        payBtn.textContent = 'Verifying payment…';
        const verRes = await fetch('/verify-payment', {
          method:  'POST',
          headers: { 'Content-Type': 'application/json' },
          body:    JSON.stringify({
            razorpay_order_id:   response.razorpay_order_id,
            razorpay_payment_id: response.razorpay_payment_id,
            razorpay_signature:  response.razorpay_signature,
          }),
        });
        const verData = await verRes.json();

        if (verData.success) {
          showPaymentSuccess();
        } else {
          showPaymentError(verData.error || 'Signature verification failed.');
        }
      },
    };

    const rzp = new window.Razorpay(options);
    rzp.on('payment.failed', e => {
      showPaymentError(e.error.description || 'Payment failed.');
    });
    rzp.open();

  } catch (err) {
    alert('Payment error: ' + err.message);
    payBtn.disabled    = false;
    payBtn.textContent = 'Upgrade Now — ₹499';
  }
});

function showPaymentSuccess() {
  document.body.insertAdjacentHTML('beforeend', `
    <div style="
      position:fixed; inset:0; background:rgba(0,0,0,0.7); z-index:9999;
      display:flex; align-items:center; justify-content:center;
    " id="pay-success-overlay">
      <div style="
        background:var(--surface); border:1px solid var(--accent);
        border-radius:20px; padding:48px; text-align:center; max-width:400px;
        box-shadow:0 0 60px var(--accent-glow);
      ">
        <div style="font-size:3rem; margin-bottom:20px;">🎉</div>
        <h3 style="color:var(--accent); margin-bottom:12px;">Payment Successful!</h3>
        <p style="margin-bottom:28px;">Your account has been upgraded to Pro. Enjoy unlimited predictions!</p>
        <button onclick="window.location.href='/dashboard'" class="btn btn-primary btn-full">Go to Dashboard →</button>
      </div>
    </div>
  `);
}

function showPaymentError(message) {
  alert('Payment verification failed: ' + message + '\n\nPlease contact support@oncolens.ai with your payment ID.');
  if (payBtn) {
    payBtn.disabled    = false;
    payBtn.textContent = 'Retry Payment';
  }
}
