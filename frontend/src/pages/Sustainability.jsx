import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { supabase } from "../lib/supabase.js";
import { authenticatedFetch } from "../lib/authenticatedFetch.js";
import "./sustainability.css";

const achievementIcons = {
  first_steps: "🌱",
  food_saver: "🌿",
  consistent_cook: "📅",
  beat_the_clock: "⏰",
  mindful_pantry: "🛡️",
  sustainability_champion: "🏆",
};

function formatDate(value) {
  return new Date(`${value}T00:00:00Z`).toLocaleDateString(
    "en-US",
    { month: "short", day: "numeric", timeZone: "UTC" }
  );
}

function formatChange(value) {
  if (value === null) return "No previous activity baseline";
  if (value === 0) return "No change from last week";
  return `${value > 0 ? "+" : ""}${value}% vs. comparable period`;
}

function MetricCard({ label, value, detail }) {
  return (
    <article className="sustainability-metric">
      <p>{label}</p>
      <strong>{value}</strong>
      <small>{detail}</small>
    </article>
  );
}

function WeeklyTrends({ trends }) {
  const maximum = Math.max(
    1,
    ...trends.flatMap(week => [
      week.consumed_events,
      week.wasted_events,
    ])
  );

  return (
    <section className="sustainability-panel">
      <h2>Weekly Activity</h2>
      <p>Consumption and waste events over the last eight weeks.</p>

      <div className="sustainability-legend">
        <span className="consumed-legend">Consumed</span>
        <span className="wasted-legend">Wasted</span>
      </div>

      <div className="sustainability-chart">
        {trends.map(week => (
          <div className="sustainability-week" key={week.week_start}>
            <div className="sustainability-bars">
              {[
                ["consumed", week.consumed_events],
                ["wasted", week.wasted_events],
              ].map(([type, count]) => (
                <div className="sustainability-bar-column" key={type}>
                  <div
                    className={`sustainability-bar ${type}`}
                    style={{ height: `${count / maximum * 85}%` }}
                    title={`${count} ${type} events`}
                  >
                    <span>{count}</span>
                  </div>
                </div>
              ))}
            </div>

            <small>
              {formatDate(week.week_start)}
              {week.partial_week ? "*" : ""}
            </small>
          </div>
        ))}
      </div>

      <small>* Current week may be incomplete. Dates use UTC.</small>
    </section>
  );
}

function QuantityBreakdown({ quantities }) {
  return (
    <section className="sustainability-panel">
      <h2>Food Quantities This Week</h2>
      <p>Quantities are grouped by measurement unit.</p>

      {quantities.length === 0 ? (
        <p>No consumption or waste recorded this week.</p>
      ) : (
        <table className="sustainability-table">
          <thead>
            <tr>
              <th>Unit</th>
              <th>Consumed</th>
              <th>Wasted</th>
            </tr>
          </thead>
          <tbody>
            {quantities.map(row => (
              <tr key={row.unit}>
                <td>{row.unit}</td>
                <td>{row.consumed}</td>
                <td>{row.wasted}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}

function Achievements({ achievements, earnedCount }) {
  return (
    <section className="sustainability-panel">
      <h2>Your Achievements</h2>
      <p>{earnedCount} of {achievements.length} achievements earned.</p>

      <div className="sustainability-achievements">
        {achievements.map(achievement => (
          <article
            key={achievement.id}
            className={`achievement-card ${
              achievement.earned ? "earned" : "locked"
            }`}
          >
            <span className="achievement-icon">
              {achievementIcons[achievement.id] || "⭐"}
            </span>

            <h3>{achievement.name}</h3>
            <p>{achievement.description}</p>

            <progress
              value={achievement.progress}
              max={achievement.target}
              aria-label={achievement.name}
            />

            <small>
              {achievement.earned
                ? "Achievement earned"
                : `${achievement.progress} / ${achievement.target}`}
            </small>
          </article>
        ))}
      </div>
    </section>
  );
}

function SustainabilityContent({ token }) {
  const [summary, setSummary] = useState(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    const controller = new AbortController();

    async function loadSummary() {
      try {
        const response = await authenticatedFetch(
          token,
          "/api/sustainability/summary",
          {
            signal: controller.signal,
            cache: "no-store",
          }
        );

        if (!response.ok) {
          throw new Error("Could not load sustainability statistics.");
        }

        const data = await response.json();

        if (active) setSummary(data);
      } catch (err) {
        if (active && err.name !== "AbortError") {
          setError(err.message);
        }
      }
    }

    loadSummary();

    return () => {
      active = false;
      controller.abort();
    };
  }, [token, attempt]);

  if (error) {
    return (
      <section className="sustainability-panel">
        <p role="alert">{error}</p>
        <button
          type="button"
          onClick={() => {
            setError("");
            setSummary(null);
            setAttempt(previous => previous + 1);
          }}
        >
          Try Again
        </button>
      </section>
    );
  }

  if (!summary) {
    return <p role="status">Loading your sustainability statistics...</p>;
  }

  const current = summary.current_week;
  const previous = summary.previous_week;

  return (
    <>
      {!summary.has_history && (
        <section className="sustainability-panel">
          <h2>Start Your Sustainability Journey</h2>
          <p>
            Record consumed or wasted food in your pantry
            to start building your personal statistics.
          </p>
          <Link to="/pantry">Visit My Pantry</Link>
        </section>
      )}

      <div className="sustainability-period">
        This week: {formatDate(current.start)} – {formatDate(current.end)}
      </div>

      <div className="sustainability-metrics">
        <MetricCard
          label="Consumed Events"
          value={current.consumed_events}
          detail={formatChange(summary.comparison.consumed_change_percent)}
        />
        <MetricCard
          label="Waste Events"
          value={current.wasted_events}
          detail={formatChange(summary.comparison.wasted_change_percent)}
        />
        <MetricCard
          label="Consumption Share"
          value={
            current.consumption_share === null
              ? "—"
              : `${current.consumption_share}%`
          }
          detail="Share of recorded food outcome events"
        />
        <MetricCard
          label="Expired Inventory"
          value={summary.expired_inventory_count}
          detail="Currently expired records, not recorded waste"
        />
      </div>

      <section className="sustainability-panel">
        <h2>Previous Week</h2>
        <p>
          {formatDate(previous.start)} – {formatDate(previous.end)}
        </p>

        <div className="sustainability-metrics">
          <MetricCard
            label="Consumed Events"
            value={previous.consumed_events}
            detail="Previous full calendar week"
          />
          <MetricCard
            label="Waste Events"
            value={previous.wasted_events}
            detail="Previous full calendar week"
          />
        </div>

        <p className="sustainability-note">
          Percentage changes compare matching weekdays, rather
          than a partial week against an entire previous week.
        </p>
      </section>

      <WeeklyTrends trends={summary.trends} />

      <QuantityBreakdown quantities={current.quantities_by_unit} />

      <Achievements
        achievements={summary.achievements}
        earnedCount={summary.earned_achievement_count}
      />

      <p className="sustainability-note">
        Statistics reflect recorded activities only.
        Inventory corrections are excluded. Missing records
        do not establish that no food was wasted.
      </p>
    </>
  );
}

export default function Sustainability() {
  const [session, setSession] = useState(undefined);

  useEffect(() => {
    let active = true;
    let authEventReceived = false;

    const { data: { subscription } } =
      supabase.auth.onAuthStateChange((_event, nextSession) => {
        authEventReceived = true;
        if (active) setSession(nextSession);
      });

    supabase.auth.getSession()
      .then(({ data }) => {
        if (active && !authEventReceived) {
          setSession(data.session);
        }
      })
      .catch(() => {
        if (active && !authEventReceived) setSession(null);
      });

    return () => {
      active = false;
      subscription.unsubscribe();
    };
  }, []);

  return (
    <div className="sustainability-page">
      <header className="sustainability-heading">
        <h1>Your Sustainability Impact</h1>
        <p>Understand your food habits and track your progress.</p>
      </header>

      {session === undefined ? (
        <p>Checking your login...</p>
      ) : !session?.access_token ? (
        <section className="sustainability-panel">
          <h2>Make Every Meal Count</h2>
          <p>Log in to view your personal sustainability statistics.</p>
          <Link to="/login">Log In</Link>
        </section>
      ) : (
        <SustainabilityContent
          key={session.access_token}
          token={session.access_token}
        />
      )}
    </div>
  );
}
