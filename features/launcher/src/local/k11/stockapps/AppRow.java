package local.k11.stockapps;

import android.app.Activity;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.SharedPreferences;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Handler;
import android.os.Looper;
import android.text.TextUtils;
import android.util.Log;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.ViewConfiguration;
import android.widget.HorizontalScrollView;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.RelativeLayout;
import android.widget.TextView;
import android.widget.Toast;
import java.text.Collator;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.json.JSONArray;
import org.json.JSONException;

/** A native view inside stock MainActivity; no service, overlay or hardware API. */
public final class AppRow {
    private static final String TAG = "K11AppRow";
    private static final int ROW_ID = 0x00d11001;
    private static final int TILE_ID_BASE = 0x00d11100;
    private static final int PURPLE = 0xff6a60ff;
    private static final int TILE_SLOT_HEIGHT = 280;
    private static final String ORDER_KEY = "package_order";
    private final Activity activity;
    private final SharedPreferences preferences;
    private final LinearLayout outer;
    private final LinearLayout strip;
    private final HorizontalScrollView scroll;
    private final ImageView left;
    private final ImageView right;
    private final Handler main = new Handler(Looper.getMainLooper());
    private final List<View> tiles = new ArrayList<View>();
    private final int gridWidth;
    private final int tileWidth;
    private final int gap = 32;
    private String fingerprint = "";
    private int firstVisible = 0;
    private int focusedIndex = 0;
    private boolean registered;
    private View movingTile;
    private List<View> moveStartOrder;
    private View heldOkTile;
    private int heldOkCode;
    private boolean heldOkLong;
    private boolean consumeBackUp;
    private boolean consumeUpRelease;
    private final Runnable longOk = new Runnable() {
        @Override public void run() {
            View tile = heldOkTile;
            if (tile == null || !tile.hasFocus() || !activity.hasWindowFocus()) return;
            heldOkLong = true;
            tile.setPressed(false);
            if (movingTile == null) beginMove(tile);
        }
    };
    private final Runnable refresh = new Runnable() {
        @Override public void run() {
            try { updateApps(); } catch (RuntimeException e) { Log.e(TAG, "Refresh failed", e); }
        }
    };
    private final BroadcastReceiver packages = new BroadcastReceiver() {
        @Override public void onReceive(Context context, Intent intent) {
            main.removeCallbacks(refresh);
            main.postDelayed(refresh, 250);
        }
    };

    public static void onResume(final Activity activity) {
        activity.getWindow().getDecorView().post(new Runnable() {
            @Override public void run() {
                if (activity.isFinishing() || activity.isDestroyed()) return;
                try {
                    View old = activity.findViewById(ROW_ID);
                    if (old != null && old.getTag() instanceof AppRow) {
                        AppRow state = (AppRow) old.getTag();
                        state.cancelOkHold();
                        state.endMove(false, false);
                        state.consumeBackUp = false;
                        state.consumeUpRelease = false;
                        state.updateApps();
                    } else {
                        new AppRow(activity).updateApps();
                    }
                } catch (RuntimeException e) {
                    Log.e(TAG, "App row unavailable; stock controls retained", e);
                } catch (LinkageError e) {
                    Log.e(TAG, "App row linkage unavailable; stock controls retained", e);
                }
            }
        });
    }

    public static void onDestroy(Activity activity) {
        View row = activity.findViewById(ROW_ID);
        if (row != null && row.getTag() instanceof AppRow) {
            AppRow state = (AppRow) row.getTag();
            state.main.removeCallbacks(state.refresh);
            state.cancelOkHold();
            if (state.registered) {
                try { activity.unregisterReceiver(state.packages); }
                catch (IllegalArgumentException ignored) { }
                state.registered = false;
            }
        }
    }

    private int resource(String name, String type) {
        return activity.getResources().getIdentifier(name, type, activity.getPackageName());
    }

    private AppRow(Activity activity) {
        this.activity = activity;
        preferences = activity.getSharedPreferences("k11_app_row", Context.MODE_PRIVATE);
        RelativeLayout root = (RelativeLayout) activity.findViewById(resource("mainLayout", "id"));
        View stockRows = activity.findViewById(resource("hgvLayout", "id"));
        View stockGrid = activity.findViewById(resource("hgv1", "id"));
        if (root == null || stockRows == null || stockGrid == null) {
            throw new IllegalStateException("Expected K11 stock layout missing");
        }
        gridWidth = stockGrid.getLayoutParams().width > 0 ? stockGrid.getLayoutParams().width : 1576;
        tileWidth = (gridWidth - 3 * gap) / 4;
        outer = new LinearLayout(activity);
        outer.setId(ROW_ID);
        outer.setTag(this);
        outer.setOrientation(LinearLayout.HORIZONTAL);
        outer.setGravity(Gravity.CENTER);
        outer.setBackgroundResource(resource("hg_bg", "drawable"));
        outer.setClipChildren(true);
        RelativeLayout.LayoutParams rowParams = new RelativeLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, 280);
        rowParams.leftMargin = 40;
        rowParams.rightMargin = 40;
        rowParams.addRule(RelativeLayout.ABOVE, stockRows.getId());

        left = arrow("ic_left", "Previous apps");
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(25, 45);
        lp.leftMargin = 54; lp.rightMargin = 53;
        outer.addView(left, lp);
        scroll = new HorizontalScrollView(activity);
        scroll.setHorizontalScrollBarEnabled(false);
        scroll.setOverScrollMode(View.OVER_SCROLL_NEVER);
        scroll.setFillViewport(false);
        scroll.setFocusable(false);
        scroll.setClipToPadding(true);
        scroll.setSmoothScrollingEnabled(true);
        strip = new LinearLayout(activity);
        strip.setOrientation(LinearLayout.HORIZONTAL);
        strip.setGravity(Gravity.CENTER_VERTICAL);
        scroll.addView(strip, new HorizontalScrollView.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, TILE_SLOT_HEIGHT));
        outer.addView(scroll, new LinearLayout.LayoutParams(gridWidth, TILE_SLOT_HEIGHT));
        right = arrow("ic_right", "More apps");
        lp = new LinearLayout.LayoutParams(25, 45);
        lp.leftMargin = 53; lp.rightMargin = 54;
        outer.addView(right, lp);
        left.setOnClickListener(new View.OnClickListener() {
            @Override public void onClick(View view) {
                if (movingTile != null) moveTile(-1);
                else focus(Math.max(0, firstVisible - 4));
            }
        });
        right.setOnClickListener(new View.OnClickListener() {
            @Override public void onClick(View view) {
                if (movingTile != null) moveTile(1);
                else focus(Math.min(tiles.size() - 1, firstVisible + 4));
            }
        });
        root.addView(outer, rowParams);
        IntentFilter filter = new IntentFilter();
        filter.addAction(Intent.ACTION_PACKAGE_ADDED);
        filter.addAction(Intent.ACTION_PACKAGE_REMOVED);
        filter.addAction(Intent.ACTION_PACKAGE_REPLACED);
        filter.addAction(Intent.ACTION_PACKAGE_CHANGED);
        filter.addDataScheme("package");
        activity.registerReceiver(packages, filter);
        registered = true;
    }

    private ImageView arrow(String drawable, String description) {
        ImageView view = new ImageView(activity);
        view.setImageResource(resource(drawable, "drawable"));
        view.setContentDescription(description);
        view.setFocusable(false);
        return view;
    }

    private static final class Entry {
        final String packageName;
        final String label;
        final Intent intent;
        final Drawable icon;
        final long version;
        Entry(String pkg, String label, Intent intent, Drawable icon, long version) {
            this.packageName = pkg; this.label = label; this.intent = intent;
            this.icon = icon; this.version = version;
        }
    }

    /** The extra vertical space keeps the trash icon above the original tile. */
    private final class Tile extends RelativeLayout {
        final LinearLayout content;
        final ImageView trash;

        Tile(final Entry app) {
            super(activity);
            content = new LinearLayout(activity);
            content.setOrientation(LinearLayout.VERTICAL);
            content.setGravity(Gravity.CENTER);
            content.setBackgroundResource(resource("item_view_selector", "drawable"));
            content.setDuplicateParentStateEnabled(true);
            RelativeLayout.LayoutParams body = new RelativeLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, 200);
            body.addRule(RelativeLayout.CENTER_VERTICAL);
            addView(content, body);
            trash = new ImageView(activity);
            trash.setImageResource(android.R.drawable.ic_menu_delete);
            trash.setColorFilter(0xffffd56b);
            trash.setScaleType(ImageView.ScaleType.FIT_CENTER);
            trash.setContentDescription("Uninstall " + app.label + " (Up)");
            trash.setFocusable(false);
            trash.setVisibility(View.INVISIBLE);
            RelativeLayout.LayoutParams icon = new RelativeLayout.LayoutParams(36, 32);
            icon.addRule(RelativeLayout.CENTER_HORIZONTAL);
            icon.topMargin = 4;
            addView(trash, icon);
            trash.setOnClickListener(new View.OnClickListener() {
                @Override public void onClick(View view) {
                    if (movingTile == Tile.this) requestUninstall();
                }
            });
        }
    }

    private List<Entry> installedApps() {
        PackageManager pm = activity.getPackageManager();
        List<Entry> result = new ArrayList<Entry>();
        for (ApplicationInfo app : pm.getInstalledApplications(0)) {
            if (!app.enabled || (app.flags & (ApplicationInfo.FLAG_SYSTEM
                    | ApplicationInfo.FLAG_UPDATED_SYSTEM_APP)) != 0) continue;
            Intent intent = pm.getLeanbackLaunchIntentForPackage(app.packageName);
            if (intent == null) intent = pm.getLaunchIntentForPackage(app.packageName);
            if (intent == null) continue;
            try {
                PackageInfo info = pm.getPackageInfo(app.packageName, 0);
                String label = String.valueOf(pm.getApplicationLabel(app));
                if ("com.netflix.ninja".equals(app.packageName)) label = "Netflix TV";
                result.add(new Entry(app.packageName, label, intent,
                        pm.getApplicationIcon(app), info.getLongVersionCode()));
            } catch (PackageManager.NameNotFoundException ignored) { }
        }
        final Collator collator = Collator.getInstance();
        Collections.sort(result, new Comparator<Entry>() {
            @Override public int compare(Entry a, Entry b) {
                int order = collator.compare(a.label, b.label);
                return order == 0 ? a.packageName.compareTo(b.packageName) : order;
            }
        });
        // Stable sorting keeps new apps alphabetical after the saved positions.
        final Map<String, Integer> positions = new HashMap<String, Integer>();
        try {
            JSONArray saved = new JSONArray(preferences.getString(ORDER_KEY, "[]"));
            for (int i = 0; i < saved.length(); i++) {
                String pkg = saved.optString(i, "");
                if (!pkg.isEmpty() && !positions.containsKey(pkg)) positions.put(pkg, i);
            }
        } catch (JSONException e) { Log.w(TAG, "Ignoring invalid saved app order", e); }
        Collections.sort(result, new Comparator<Entry>() {
            @Override public int compare(Entry a, Entry b) {
                Integer x = positions.get(a.packageName), y = positions.get(b.packageName);
                return Integer.compare(x == null ? Integer.MAX_VALUE : x,
                        y == null ? Integer.MAX_VALUE : y);
            }
        });
        return result;
    }

    private void updateApps() {
        List<Entry> apps = installedApps();
        StringBuilder key = new StringBuilder();
        for (Entry app : apps) key.append(app.packageName).append(':').append(app.version)
                .append(':').append(app.label).append(':').append(app.intent.getComponent()).append('\n');
        if (fingerprint.equals(key.toString()) && !tiles.isEmpty()) return;
        // Package changes can remove the selected app. Discard an unconfirmed
        // move before rebuilding; never persist a partly edited/stale list.
        cancelOkHold();
        endMove(false, false);
        boolean hadFocus = outer.hasFocus();
        String focusedPackage = focusedIndex < tiles.size() && tiles.get(focusedIndex).getTag() instanceof Entry
                ? ((Entry) tiles.get(focusedIndex).getTag()).packageName : null;
        strip.removeAllViews();
        tiles.clear();
        firstVisible = 0;
        int restore = 0;
        for (int i = 0; i < apps.size(); i++) {
            Entry app = apps.get(i);
            View tile = tile(app);
            tile.setId(TILE_ID_BASE + i);
            LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(tileWidth, TILE_SLOT_HEIGHT);
            params.rightMargin = i == apps.size() - 1 ? 0 : gap;
            strip.addView(tile, params);
            tiles.add(tile);
            if (app.packageName.equals(focusedPackage)) restore = i;
        }
        if (apps.isEmpty()) {
            TextView empty = new TextView(activity);
            empty.setText("No installed apps"); empty.setTextSize(21); empty.setTextColor(Color.WHITE);
            empty.setGravity(Gravity.CENTER);
            strip.addView(empty, new LinearLayout.LayoutParams(gridWidth, 200));
        }
        fingerprint = key.toString();
        focusedIndex = restore;
        scroll.scrollTo(0, 0);
        arrows();
        if (hadFocus && !tiles.isEmpty()) focus(restore);
        Log.i(TAG, "App row ready: " + apps.size() + " non-system apps; four visible; horizontal navigation");
    }

    private View tile(final Entry app) {
        Tile tile = new Tile(app);
        tile.setTag(app);
        tile.setFocusable(true);
        tile.setClickable(true);
        tile.setDescendantFocusability(ViewGroup.FOCUS_BLOCK_DESCENDANTS);
        tile.setContentDescription(app.label);
        ImageView icon = new ImageView(activity);
        icon.setImageDrawable(app.icon);
        icon.setScaleType(ImageView.ScaleType.FIT_CENTER);
        tile.content.addView(icon, new LinearLayout.LayoutParams(112, 92));
        TextView label = new TextView(activity);
        label.setText(app.label); label.setTextColor(PURPLE); label.setTextSize(21);
        label.setGravity(Gravity.CENTER); label.setSingleLine(true);
        label.setEllipsize(TextUtils.TruncateAt.END);
        LinearLayout.LayoutParams textParams = new LinearLayout.LayoutParams(tileWidth - 32,
                ViewGroup.LayoutParams.WRAP_CONTENT);
        textParams.topMargin = 16;
        tile.content.addView(label, textParams);
        TextView hint = new TextView(activity);
        hint.setText(canUninstall(app) ? "◀ Move ▶ · OK: save · ↑ delete" : "◀ Move ▶   ·   OK: save");
        hint.setTextSize(16); hint.setTextColor(0xffffd56b);
        hint.setGravity(Gravity.CENTER); hint.setSingleLine(true);
        hint.setVisibility(View.GONE);
        LinearLayout.LayoutParams hintParams = new LinearLayout.LayoutParams(tileWidth - 24,
                ViewGroup.LayoutParams.WRAP_CONTENT);
        hintParams.topMargin = 8;
        tile.content.addView(hint, hintParams);
        tile.setOnFocusChangeListener(new View.OnFocusChangeListener() {
            @Override public void onFocusChange(View view, boolean hasFocus) {
                label.setTextColor(hasFocus ? Color.WHITE : PURPLE);
                if (hasFocus) {
                    focusedIndex = tiles.indexOf(view);
                    reveal(focusedIndex);
                } else {
                    if (heldOkTile == view) cancelOkHold();
                    if (movingTile == view) endMove(false, false);
                }
            }
        });
        tile.setOnKeyListener(new View.OnKeyListener() {
            @Override public boolean onKey(View view, int keyCode, KeyEvent event) {
                if (keyCode == KeyEvent.KEYCODE_DPAD_CENTER || keyCode == KeyEvent.KEYCODE_ENTER
                        || keyCode == KeyEvent.KEYCODE_NUMPAD_ENTER) return okKey(view, keyCode, event);
                if (keyCode == KeyEvent.KEYCODE_BACK && (movingTile != null || consumeBackUp)) {
                    if (event.getAction() == KeyEvent.ACTION_DOWN) {
                        consumeBackUp = true;
                        endMove(false, true);
                    } else if (event.getAction() == KeyEvent.ACTION_UP) consumeBackUp = false;
                    return true;
                }
                if (keyCode == KeyEvent.KEYCODE_DPAD_UP && (movingTile != null || consumeUpRelease)) {
                    if (event.getAction() == KeyEvent.ACTION_DOWN) {
                        consumeUpRelease = true;
                        if (event.getRepeatCount() == 0 && movingTile != null) requestUninstall();
                    } else if (event.getAction() == KeyEvent.ACTION_UP) consumeUpRelease = false;
                    return true;
                }
                if (movingTile != null && keyCode == KeyEvent.KEYCODE_DPAD_DOWN) return true;
                if (keyCode != KeyEvent.KEYCODE_DPAD_LEFT && keyCode != KeyEvent.KEYCODE_DPAD_RIGHT) return false;
                if (event.getAction() == KeyEvent.ACTION_DOWN) {
                    int direction = keyCode == KeyEvent.KEYCODE_DPAD_LEFT ? -1 : 1;
                    if (movingTile != null) moveTile(direction);
                    else focus(tiles.indexOf(view) + direction);
                }
                return true;
            }
        });
        tile.setOnLongClickListener(new View.OnLongClickListener() {
            @Override public boolean onLongClick(View view) {
                if (movingTile == null) beginMove(view);
                return true;
            }
        });
        tile.setOnClickListener(new View.OnClickListener() {
            @Override public void onClick(View view) {
                if (movingTile != null) { endMove(true, true); return; }
                try {
                    activity.startActivity(new Intent(app.intent).addFlags(
                            Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_RESET_TASK_IF_NEEDED));
                } catch (RuntimeException e) {
                    Log.w(TAG, "App launch unavailable: " + app.packageName, e);
                    Toast.makeText(activity, "Unable to open " + app.label, Toast.LENGTH_SHORT).show();
                }
            }
        });
        return tile;
    }

    private boolean okKey(View tile, int code, KeyEvent event) {
        if (event.getAction() == KeyEvent.ACTION_DOWN) {
            if (heldOkTile == null) {
                heldOkTile = tile;
                heldOkCode = code;
                heldOkLong = false;
                tile.setPressed(true);
                main.postDelayed(longOk, ViewConfiguration.getLongPressTimeout());
            }
        } else if (event.getAction() == KeyEvent.ACTION_UP) {
            boolean click = heldOkTile == tile && heldOkCode == code && !heldOkLong
                    && !event.isCanceled() && tile.hasFocus() && activity.hasWindowFocus();
            cancelOkHold();
            if (click) tile.performClick();
        }
        // Consume repeats and the release of a long hold: entering move mode
        // must never also open the app or immediately confirm its position.
        return true;
    }

    private void cancelOkHold() {
        main.removeCallbacks(longOk);
        if (heldOkTile != null) heldOkTile.setPressed(false);
        heldOkTile = null;
        heldOkLong = false;
    }

    private void beginMove(View tile) {
        if (!tiles.contains(tile)) return;
        tile.requestFocus();
        movingTile = tile;
        moveStartOrder = new ArrayList<View>(tiles);
        GradientDrawable border = new GradientDrawable();
        border.setColor(0xff302746);
        border.setCornerRadius(12);
        border.setStroke(5, 0xffffd56b);
        ((Tile) tile).content.setBackground(border);
        ((Tile) tile).content.getChildAt(2).setVisibility(View.VISIBLE);
        Entry app = (Entry) tile.getTag();
        ((Tile) tile).trash.setVisibility(canUninstall(app) ? View.VISIBLE : View.INVISIBLE);
        String help = "Left/Right moves; OK saves; Back cancels."
                + (canUninstall(app) ? " Up uninstalls after confirmation." : "");
        tile.setContentDescription("Moving " + app.label + ". " + help);
        Toast.makeText(activity, help, Toast.LENGTH_SHORT).show();
    }

    private boolean canUninstall(Entry app) {
        return !"cm.aptoidetv.pt".equals(app.packageName) && !"cm.aptoide.pt".equals(app.packageName);
    }

    private void requestUninstall() {
        if (movingTile == null) return;
        Entry app = (Entry) movingTile.getTag();
        // Keep the guard on the action as well as the visible icon: Up must
        // silently do nothing for either Aptoide package, while moving works.
        if (!canUninstall(app)) return;
        try {
            ApplicationInfo info = activity.getPackageManager().getApplicationInfo(app.packageName, 0);
            if ((info.flags & (ApplicationInfo.FLAG_SYSTEM | ApplicationInfo.FLAG_UPDATED_SYSTEM_APP)) != 0) return;
            cancelOkHold();
            endMove(false, false);
            Intent uninstall = new Intent(Intent.ACTION_UNINSTALL_PACKAGE,
                    Uri.parse("package:" + app.packageName));
            uninstall.setClassName("com.android.packageinstaller",
                    "com.android.packageinstaller.UninstallerActivity");
            // Its existing TV confirmation dialog is the only deletion path;
            // never call privileged silent-delete APIs from the launcher.
            activity.startActivity(uninstall);
        } catch (PackageManager.NameNotFoundException e) {
            main.post(refresh);
        } catch (RuntimeException e) {
            Log.w(TAG, "Uninstall confirmation unavailable: " + app.packageName, e);
            Toast.makeText(activity, "Unable to uninstall " + app.label, Toast.LENGTH_SHORT).show();
        }
    }

    private void moveTile(int direction) {
        int index = tiles.indexOf(movingTile);
        int next = index + direction;
        if (index < 0 || next < 0 || next >= tiles.size()) return;
        Collections.swap(tiles, index, next);
        layoutOrder();
        focusedIndex = next;
        movingTile.requestFocus();
        reveal(next);
    }

    private void layoutOrder() {
        // Reorder attached children without detaching the focused view. Keeping
        // it attached preserves the in-flight long-press key and remote focus.
        for (int i = 0; i < tiles.size(); i++) {
            View tile = tiles.get(i);
            tile.setId(TILE_ID_BASE + i);
            LinearLayout.LayoutParams params = (LinearLayout.LayoutParams) tile.getLayoutParams();
            params.rightMargin = i == tiles.size() - 1 ? 0 : gap;
            tile.setLayoutParams(params);
            strip.bringChildToFront(tile);
        }
        strip.requestLayout();
        strip.invalidate();
    }

    private void endMove(boolean save, boolean notify) {
        if (movingTile == null) return;
        View tile = movingTile;
        if (save) {
            JSONArray order = new JSONArray();
            for (View item : tiles) order.put(((Entry) item.getTag()).packageName);
            if (!preferences.edit().putString(ORDER_KEY, order.toString()).commit()) {
                Toast.makeText(activity, "Could not save order. Press OK to retry.", Toast.LENGTH_SHORT).show();
                return;
            }
            fingerprint = "";
        }
        movingTile = null;
        if (!save && moveStartOrder != null) {
            tiles.clear();
            tiles.addAll(moveStartOrder);
            layoutOrder();
        }
        moveStartOrder = null;
        ((Tile) tile).content.setBackgroundResource(resource("item_view_selector", "drawable"));
        ((Tile) tile).content.getChildAt(2).setVisibility(View.GONE);
        ((Tile) tile).trash.setVisibility(View.INVISIBLE);
        tile.setContentDescription(((Entry) tile.getTag()).label);
        focusedIndex = tiles.indexOf(tile);
        reveal(focusedIndex);
        if (notify) Toast.makeText(activity, save ? "App order saved" : "Move cancelled",
                Toast.LENGTH_SHORT).show();
    }

    private void focus(int index) {
        if (index >= 0 && index < tiles.size()) tiles.get(index).requestFocus();
    }

    private void reveal(int index) {
        if (index < firstVisible) firstVisible = index;
        if (index >= firstVisible + 4) firstVisible = index - 3;
        firstVisible = Math.max(0, Math.min(firstVisible, Math.max(0, tiles.size() - 4)));
        scroll.smoothScrollTo(firstVisible * (tileWidth + gap), 0);
        arrows();
    }

    private void arrows() {
        left.setAlpha(firstVisible > 0 ? 1.0f : 0.25f);
        right.setAlpha(firstVisible + 4 < tiles.size() ? 1.0f : 0.25f);
        left.setVisibility(tiles.size() > 4 ? View.VISIBLE : View.INVISIBLE);
        right.setVisibility(tiles.size() > 4 ? View.VISIBLE : View.INVISIBLE);
    }
}
