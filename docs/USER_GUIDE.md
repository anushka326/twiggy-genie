# Using Twiggy Genie

Start on the [local website](http://localhost:5173). See [setup and verification](PHASE_5B_REPORT.md) for the two terminals. Purchases, timestamps and status changes are simulated. No restaurant receives an order and there are no payments.

1. **Create an account.** Choose Get started, enter an email and password, then complete the profile. Select one of the six supported cities. Enter the address and decimal coordinates from a map pin. Use my location asks for browser permission only when pressed. Check both coordinates before saving.
2. **Choose your limits.** Select vegetarian, Jain-friendly, eggetarian or non-vegetarian. Mark any of the seven supported exclusions and set a whole-rupee budget. The menu uses the recorded tags. It cannot guarantee real-world allergen safety.
3. **Ask Genie.** Try “Find vegetarian food under ₹400.” Tap a suggested prompt or type and send. The activity indicator shows elapsed time during a request. Expand MCP calls to see the actual operation, permitted arguments, timing and result. A single reply can arrive in one piece.
4. **Choose or edit.** Tap Add on a recommendation or say “Add two of the second option.” If you have a single line, try “Make it one instead.” Use Discover to search directly, filter by cuisine and open a menu. Photos are representative. Similar names can refer to different catalogue IDs.
5. **Use the cart.** Compare the total with the effective budget. Adjust units, remove a line or deliberately clear the cart to switch restaurants. A rejected edit leaves the server cart unchanged. Refresh after using an external assistant.
6. **Review.** Check each line, quantity, amount, destination and ETA. Confirm order or type a clear yes while the current prompt is displayed. Choose Edit cart or Cancel checkout to stop. Orders above ₹2,000 require a second explicit decision. A changed or expired preview needs a new review.
7. **Follow an order.** The chat card and Orders show server status and timestamps. Use Track order for details. When eligible, choose Cancel order and confirm. The simulator stops at Delivered or Cancelled.
8. **Resume.** Open Conversations from the side panel or mobile header. Choose an existing chat, rename it with the pencil or start another. The latest receipt in the same chat can support a “my usual” suggestion. Long-term favorites are unavailable. Edit permanent restrictions only through Preferences.
9. **Recover safely.** On an interrupted turn, reload the conversation. Check the cart and Orders before making another change. If a purchase might have succeeded, do not submit it again. Sign back in after session expiry. Log out on a shared device.

The [MCP hub](http://localhost:5173/mcp) contains the public endpoint and example arguments. Keep tokens private. Follow the [client setup instructions](MCP_CLIENT_SETUP.md) to use an external client.
